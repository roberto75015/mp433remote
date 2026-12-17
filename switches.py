# define and manage interruptors
import json
import dio433

switches = [
    # name, sender, interruptor
    ( 'Qidi', 7128122, 0 ),
    ( 'Rasp', 29014766, 0 ),
#    ( 'unused', 7128122, 5 ),  # sound like a duplicate of the first one
]

# The last state sent to each switch is saved in this file on the board's flash, so it
# survives a reset. It is only shown again after a reset: nothing is transmitted at boot,
# so a change made meanwhile with the original remote is never undone.
STATE_FILE = "switchstate.json"

# incremented on every switch, so clients can tell when something changed
version = 0

def _key(i):
    # keyed by sender and unit rather than position or name, so editing the table above
    # (renaming, reordering, adding switches) keeps the saved states of the others
    return f"{switches[i][1]}:{switches[i][2]}"

def _load():
    try:
        with open(STATE_FILE) as f:
            saved = json.load(f)
        return [bool(saved.get(_key(i), False)) for i in range(len(switches))]
    except Exception:
        # no file yet, or unreadable (e.g. power lost while writing): start with all off
        return [False] * len(switches)

def _save():
    try:
        with open(STATE_FILE, "w") as f:
            json.dump({_key(i): state[i] for i in range(len(switches))}, f)
    except Exception as e:
        print("Cannot save switch state:", e)

state = _load()

def switch(newstate, intno):
    global version

    interruptor = switches[intno]
    dio433.dio433(onoff=newstate, pinno=None, sender=interruptor[1], interruptor=interruptor[2])
    version += 1
    if state[intno] != newstate:
        state[intno] = newstate
        _save()     # write only on a change, to spare the flash

def nswitches():
    return len(switches)

if __name__ == "__main__":
    for i in range(len(switches)):
        s = switches[i]
        print(f"Interruptor: {s[0]}, Sender: {s[1]}, Interruptor ID: {s[2]}, Saved state: {state[i]}")
