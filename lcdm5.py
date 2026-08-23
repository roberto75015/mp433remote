
import board

if board.m5atom():
    import drivers.st7789py as st7789
    import tft_config_atoms3r as tft_config
    import fonts.vga2_8x16 as font
    bgcolor = st7789.BLACK
    fgcolor = st7789.WHITE
elif board.m5core():
    import drivers.st7789py as st7789
    import tft_config_m5 as tft_config
    import fonts.vga2_16x32 as font
    fgcolor = st7789.BLACK
    bgcolor = st7789.WHITE
else:
    fgcolor = bgcolor = None

def lines():
    global tft
    if tft is None:
        return 24
    return int(tft.height/font.HEIGHT)

def columns():
    global tft
    if tft is None:
        return 128
    return int(tft.width/font.WIDTH)

def init():
    global tft, bgcolor
    if bgcolor is None:
        tft = None
        return
    tft = tft_config.config()
    tft.vscrdef(tft_config.TFA, 240, tft_config.BFA)
    tft.fill(bgcolor)

def print00(col, line, text):
    global tft, fgcolor, bgcolor
    if tft is None:
        print(text)
        return
    tft.text(font, text, col*font.WIDTH, line*font.HEIGHT, fgcolor, bgcolor)

def backlight_on():
    if tft is None:
        return
    tft_config.backlight_on()

def backlight_off():
    if tft is None:
        return
    tft_config.backlight_off()

def clear():
    global tft
    if tft is None:
        return
    tft.fill(bgcolor)
