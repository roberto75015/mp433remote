
import board
import time
import micropython
from machine import Pin

# The button is tracked as a debounced up/down state. A level change is accepted only
# when it differs from the current state and at least DEBOUNCE_MS have passed since the
# last accepted change, so contact bounce cannot create extra presses, and a level read
# mid-bounce cannot pair a release with the timestamp of an older press (false long press).
DEBOUNCE_MS = 30

# Queue of press durations (ms), filled on each release and drained by nextPress().
# Fixed size, so the IRQ handler never allocates memory.
_QLEN = 8
_queue = [0] * _QLEN
_qhead = 0  # incremented on each release
_qtail = 0  # incremented by nextPress()

_down = False       # debounced state: True while the button is pressed

def _update(v):
    global _down, _lastChange
    global _buttonLastEvent, _buttonLastDown, _buttonLastEventTicks, _buttonCount
    global _qhead

    now = time.ticks_ms()
    down = (v == 0)
    if down == _down:
        return
    if time.ticks_diff(now, _lastChange) < DEBOUNCE_MS:
        return
    _down = down
    _lastChange = now
    if down:
        _buttonLastDown = now
    else:
        _buttonLastEvent = now
        _buttonLastEventTicks = time.ticks_diff(now, _buttonLastDown)
        _buttonCount += 1
        _queue[_qhead % _QLEN] = _buttonLastEventTicks
        _qhead += 1

def buttonirq(pin):
    _update(pin.value())

def _pollcb(_):
    _update(bpin.value())

def _poll():
    # Re-read the pin, to catch a final level whose edge arrived inside the debounce
    # window and was ignored. Run through the scheduler, like the IRQ handler, so the
    # two can never interleave and record the same transition twice.
    try:
        micropython.schedule(_pollcb, None)
    except RuntimeError:
        pass    # scheduler queue full: the IRQ handler is busy anyway, try next time

def nextPress():
    """Return the duration (ms) of the oldest unread press, or None if there is none."""
    global _qtail
    _poll()
    if _qhead - _qtail > _QLEN:
        _qtail = _qhead - _QLEN  # queue overflowed: skip the presses that were overwritten
    if _qtail == _qhead:
        return None
    d = _queue[_qtail % _QLEN]
    _qtail += 1
    return d

def pending():
    """True if there are unread presses."""
    _poll()
    return _qhead != _qtail

def heldMs():
    """How long (ms) the button has been held down so far, 0 if it is not pressed."""
    _poll()
    if not _down:
        return 0
    return time.ticks_diff(time.ticks_ms(), _buttonLastDown)

def count():
    global _buttonCount
    return _buttonCount

def lastEvent():
    global _buttonLastEvent
    return _buttonLastEvent

def lastEventTicks():
    global _buttonLastEventTicks
    return _buttonLastEventTicks

def init():
    global bpin
    global _buttonLastEvent
    global _buttonLastDown
    global _buttonLastEventTicks
    global _buttonCount
    global _lastChange
    _buttonCount = 0
    _buttonLastEvent = time.ticks_ms()
    _buttonLastDown = time.ticks_ms()
    _buttonLastEventTicks = 0
    _lastChange = time.ticks_ms()
    if board.pico():
        bpin = Pin(5, mode=Pin.IN, pull=Pin.PULL_UP)
    elif board.m5atom():
        bpin = Pin(41, mode=Pin.IN)
    elif board.m5nano():
        bpin = Pin(9, mode=Pin.IN)
    elif board.m5core():	# LCR: 39,38,37
        bpin = Pin(38, mode=Pin.IN)
    bpin.irq(handler=buttonirq)
