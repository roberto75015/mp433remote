import socket
import json
import machine
import time

RESYNC_HOUR = 3         # daily re-sync at 03:30 local time, just after the summer/winter
RESYNC_MINUTE = 30      # time changes (02:00 -> 03:00 in March, 03:00 -> 02:00 in October)
RETRY_SECONDS = 3600    # after a failed sync, retry every hour

_ok = False             # last sync succeeded
_lastAttempt = 0        # time.time() of the last attempt
_day = None             # local day of month of the last successful sync

def last_sunday(year, month):
    """Ritorna la data dell'ultima domenica di un dato mese."""
    # Parti dal giorno 31 e vai a ritroso
    for day in range(31, 24, -1):  # Ultima settimana del mese
        try:
            t = time.mktime((year, month, day, 0, 0, 0, 0, 0))
            weekday = time.gmtime(t)[6]  # 6 = domenica
            if weekday == 6:
                return (year, month, day)
        except:
            continue
    return None

def is_dst_europe(utc):
    """True if European summer time is in effect at utc (seconds, UTC).

    The EU switches at 01:00 UTC on the last Sunday of March and of October.
    Takes the UTC time explicitly instead of reading the board's clock, which is
    not set yet when this is used to set it (cold boot: 2021-01-01 or 2000-01-01).
    """
    year = time.gmtime(utc)[0]
    start = last_sunday(year, 3)
    end = last_sunday(year, 10)
    if start is None or end is None:
        return False  # Non può calcolare
    return time.mktime(start + (1, 0, 0, 0, 0)) <= utc < time.mktime(end + (1, 0, 0, 0, 0))

def xwsettime():
    """Set the clock from the local gateway, which returns local time. True on success."""
    s = None
    try:
        addr = socket.getaddrinfo("192.168.1.1", 880)[0][-1]
        s = socket.socket()
        s.settimeout(12)
        s.connect(addr)
        s.settimeout(4)
        s.send("GET /localtime.php\r\n\r\n")
        t = json.loads(s.recv(512))
        machine.RTC().datetime((t['tm_year']+1900, t['tm_mon']+1, t['tm_mday'], 0, t['tm_hour'], t['tm_min'], t['tm_sec'], 0))
        return True
    except Exception as err:
        print("Local time error:", err)
        return False
    finally:
        if s is not None:
            s.close()

def ntpsettime():
    """Set the clock from NTP (UTC) converted to Italian time (CET/CEST). True on success."""
    import ntptime
    ntptime.timeout = 8
    try:
        utc = ntptime.time()
    except Exception as err:
        print("NTP error:", err)
        return False
    t = utc + 3600          # CET = UTC+1
    if is_dst_europe(utc):
        t += 3600           # CEST = UTC+2
    tm = time.gmtime(t)
    machine.RTC().datetime((tm[0], tm[1], tm[2], tm[6] + 1, tm[3], tm[4], tm[5], 0))
    return True

def sync(local=False):
    """Set the clock, from the local gateway or from NTP. True on success."""
    global _ok, _lastAttempt, _day
    _ok = xwsettime() if local else ntpsettime()
    _lastAttempt = time.time()
    if _ok:
        _day = time.localtime()[2]
    return _ok

def resyncIfDue(local=False):
    """Call regularly: re-syncs once a day at 03:30, or every hour while syncing fails.

    Keeps the clock from drifting and applies the summer/winter time change on the
    night it happens, without restarting the board. Blocks while syncing (a few
    seconds at most), like the sync at boot.
    """
    if _ok:
        t = time.localtime()
        due = t[2] != _day and (t[3], t[4]) >= (RESYNC_HOUR, RESYNC_MINUTE)
    else:
        due = time.time() - _lastAttempt >= RETRY_SECONDS
    if due:
        print("Time re-sync:", "ok" if sync(local) else "failed")

if __name__ == "__main__":
    print("Sync:", sync())
    print("Local time:", time.localtime())
