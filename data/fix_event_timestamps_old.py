#!/usr/bin/env python3
import rosbag
import argparse
from copy import deepcopy


def normalize_ts_list(ts_list):
    """Return a new list of (secs, nsecs) that is strictly increasing.
    We add small increments in nsecs when needed. eps_ns controls increment.
    """
    out = []
    for i, (s, n) in enumerate(ts_list):
        if i == 0:
            out.append([int(s), int(n)])
        else:
            prev_s, prev_n = out[-1]
            # if current <= prev, bump by eps
            if (s < prev_s) or (s == prev_s and n <= prev_n):
                # add one eps (we choose eps later)
                out.append([prev_s, prev_n + 1])
            else:
                out.append([int(s), int(n)])
        # normalize nsecs overflow if needed
        if out[-1][1] >= 1_000_000_000:
            extra = out[-1][1] // 1_000_000_000
            out[-1][0] += extra
            out[-1][1] = out[-1][1] % 1_000_000_000
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--in", dest="inbag", required=True)
    p.add_argument("--out", dest="outbag", required=True)
    p.add_argument("--topic", default="/dvs/events")
    p.add_argument(
        "--eps_ns",
        type=int,
        default=1000,
        help="minimum ns increment for duplicate timestamps (default 1000 ns = 1 us)",
    )
    args = p.parse_args()

    inbag = rosbag.Bag(args.inbag, "r")
    outbag = rosbag.Bag(args.outbag, "w")

    count_fixed = 0
    total = 0

    for topic, msg, t in inbag.read_messages():
        total += 1
        if topic == args.topic:
            # copy message to avoid side effects
            msg2 = deepcopy(msg)
            # gather ts list as ints
            ts_list = [(int(ev.ts.secs), int(ev.ts.nsecs)) for ev in msg2.events]
            if len(ts_list) >= 2:
                # first, try to make strictly increasing using eps_ns
                fixed = False
                prev_sec, prev_nsec = ts_list[0]
                new_ts = [[prev_sec, prev_nsec]]
                for s, n in ts_list[1:]:
                    if (s < prev_sec) or (s == prev_sec and n <= prev_nsec):
                        # bump by eps_ns
                        new_nsec = prev_nsec + args.eps_ns
                        new_sec = prev_sec
                        if new_nsec >= 1_000_000_000:
                            new_sec += new_nsec // 1_000_000_000
                            new_nsec = new_nsec % 1_000_000_000
                        new_ts.append([new_sec, new_nsec])
                        prev_sec, prev_nsec = new_sec, new_nsec
                        fixed = True
                    else:
                        new_ts.append([int(s), int(n)])
                        prev_sec, prev_nsec = int(s), int(n)
                if fixed:
                    # write back fixed timestamps to events
                    for ev, (s, n) in zip(msg2.events, new_ts):
                        ev.ts.secs = int(s)
                        ev.ts.nsecs = int(n)
                    count_fixed += 1
            # write modified msg
            outbag.write(topic, msg2, t)
        else:
            outbag.write(topic, msg, t)

    inbag.close()
    outbag.close()
    print("Processed %d messages, fixed %d EventArray packets." % (total, count_fixed))


if __name__ == "__main__":
    main()
