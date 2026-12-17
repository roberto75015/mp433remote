
import sys
import time
import asyncio

import board
import switches
import button
import buzzer
import timesync
import lcd
import wifi
import env4sensor
import webserver
import gps

def getScreenContent(page, pageSize):
    lines = []
    firstLine = pageSize*page
    for i in range(pageSize):
        x = (i+firstLine)%6
        s = 0
        if x == s:
            t = ""
            for i in range(switches.nswitches()):
                t += " " if t != "" else ""
                interruptor = switches.switches[i]
                #t += f"{interruptor[0]}:"
                t += f"S{i}:"
                t += "1" if switches.state[i] else "0"
            lines.append(t)
        elif x == (s:=s+1):
            # signal level
            signal = wifi.wlan.status('rssi')
            ifconfig = wifi.wlan.ifconfig()
            lines.append("wifi:"+wifi.ssid+" IP:"+ifconfig[0]+" "+str(signal))
        elif x == (s:=s+1):
            if gps.active():
                lines.append(gps.data())
            else:
                t = env4sensor.sensorValues()
                if t is not None:
                    t = t + str.format(" {:.1f}C", board.temperature())
                else:
                    t = str.format("CPU Temp: {:.1f}C", board.temperature())
                lines.append(t)
        elif x == (s:=s+1):
            # battery level
            level = board.batteryLevel()
            if level is not None:
                lines.append("Battery: "+str(level))
            else:
                lines.append("No battery")
        elif x == (s:=s+1):
            t = '.'.join(str(x) for x in sys.implementation.version if x != '')
            lines.append("Micropython "+t)
        elif x == (s:=s+1):
            t = str(sys.implementation._machine)
            #t = t.replace("Raspberry Pi ", "")
            t = t.replace("with ", "")
            lines.append(t)
    return lines

# Button-driven switch mode:
#   long press            -> enter switch selection (starts on S0)
#   short press           -> select the next switch
#   long press            -> flip the selected switch and go back to normal
#   no press for 10s      -> cancel, back to normal
LONG_MS = 700
SELECT_TIMEOUT = 10

def switchLabel(i):
    return f"S{i} {switches.switches[i][0]}:{'ON' if switches.state[i] else 'OFF'}"

def getSelectContent(selected, pageSize):
    # list every switch with a cursor when they fit, otherwise only the selected one
    n = switches.nswitches()
    if pageSize >= n:
        lines = [("> " if i == selected else "  ") + switchLabel(i) for i in range(n)]
    else:
        lines = ["> " + switchLabel(selected)]
    while len(lines) < pageSize:
        lines.append("")
    return lines

def getHint(selected):
    # instruction shown on the last line in place of the clock, None to show the clock
    held = button.heldMs() >= LONG_MS
    if selected is None:
        return "release:switches" if held else None
    target = "OFF" if switches.state[selected] else "ON"
    if held:
        return "release: " + target
    return "tap:nxt hold:" + target

def flip(i):
    newstate = not switches.state[i]
    lcd.printline(lcd.lines()-1, f"S{i} -> {'ON' if newstate else 'OFF'}")
    buzzer.play(5)
    switches.switch(newstate, i)

async def nap(ms, watchHold):
    # sleep up to ms, returning False early when a press is waiting or (if watchHold)
    # the button has just been held long enough to show the release hint
    end = time.ticks_add(time.ticks_ms(), ms)
    while True:
        left = time.ticks_diff(end, time.ticks_ms())
        await asyncio.sleep_ms(max(0, min(left, 50)))
        if button.pending():
            return False
        if watchHold and button.heldMs() >= LONG_MS:
            return False
        if time.ticks_diff(end, time.ticks_ms()) <= 0:
            return True

async def main():
    wifi.connect()

    lcd.printlineCenter(lcd.centerLine(), "Syncing time..")
    localTime = "xwaregw" in wifi.ssid    # on the xware network, time comes from the gateway
    timesync.sync(local=localTime)
    lcd.printline(lcd.centerLine(), "")

    asyncio.create_task(asyncio.start_server(webserver.webserver, "0.0.0.0", 80))

    if board.pico():
        LOOP_SLEEP = 250
    else:
        LOOP_SLEEP = 1000
    LCD_TIMER = 60

    lcdOnTimer = time.time()+LCD_TIMER
    prevNrequests = webserver.nrequests
    prevtime = time.localtime()
    prevTickMs = time.ticks_ms()
    page = 0
    sleepMs = 0
    selected = None     # None: normal mode, otherwise index of the switch being selected
    selectTimer = 0
    prevHint = None

    while True:
        timesync.resyncIfDue(local=localTime)

        redraw = False
        while (d := button.nextPress()) is not None:
            redraw = True
            if lcdOnTimer == 0:
                # display was off: a press only wakes it up
                lcd.backlightOn()
            elif selected is None:
                if d >= LONG_MS:
                    selected = 0
                    buzzer.play(4)
                else:
                    page += 1
                    buzzer.play(page%4)
            elif d >= LONG_MS:
                flip(selected)
                selected = None
                page = 0
            else:
                selected = (selected+1) % switches.nswitches()
                buzzer.play(1)
            lcdOnTimer = time.time()+LCD_TIMER
            selectTimer = time.time()+SELECT_TIMEOUT

        if selected is not None and time.time() > selectTimer:
            selected = None
            page = 0
            redraw = True
            buzzer.play(8)

        if prevNrequests != webserver.nrequests:
            prevNrequests = webserver.nrequests
            if lcdOnTimer == 0:
                lcdOnTimer = time.time()+LCD_TIMER
                page = 0
                lcd.backlightOn()

        if not redraw and lcdOnTimer > 0:
            if time.time() > lcdOnTimer:
                lcdOnTimer = 0
                lcd.backlightOff()

        if lcdOnTimer != 0:
            pageSize = lcd.lines()-1
            if selected is None:
                lines = getScreenContent(page, pageSize)
            else:
                lines = getSelectContent(selected, pageSize)
            for lineno in range(pageSize):
                if lines[lineno] != None:
                    if redraw or not lcd.hscrolling(lineno):
                        lcd.printline(lineno, lines[lineno])

            # last line: instructions while using the button, the clock otherwise
            hint = getHint(selected)
            t = time.localtime()
            if hint is not None:
                lcd.printline(lcd.lines()-1, hint)
            elif prevHint is not None or t[3:6] != prevtime[3:6]:
                sleepMsDebug = ""
                #sleepMsDebug = str(sleepMs)+"< "
                lcd.printlineRight(lcd.lines()-1, sleepMsDebug + str.format("{:02d}:{:02d}:{:02d}", t[3], t[4], t[5]))
            prevHint = hint
            prevtime = t

        sleepMs = LOOP_SLEEP - time.ticks_diff(time.ticks_ms(), prevTickMs)
        # wake early on a press so the button feels instant even with the 1s loop of the M5 boards
        fullSleep = await nap(max(0, sleepMs), lcdOnTimer != 0 and button.heldMs() < LONG_MS)
        prevTickMs = time.ticks_ms()

        # scroll only after a full sleep, so presses do not speed up scrolling
        if fullSleep and lcdOnTimer != 0:
            lcd.hscroll()


# Initialize everything
board.init()
lcd.init()
button.init()
buzzer.init()
buzzer.play(7)

# Main loop to listen for connections
while True:
    try:
        asyncio.run(main())       
    except KeyboardInterrupt:
        lcd.clear()
        lcd.backlightOn()
        lcd.printlineCenter(lcd.centerLine(), "stopped")
        time.sleep(2)
        lcd.backlightOff()
        raise
    finally:
        asyncio.new_event_loop()
