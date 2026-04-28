#!/usr/bin/env python3
import rosbag
import argparse
from collections import Counter


def ts_tuple(e):
    return (int(e.ts.secs), int(e.ts.nsecs))


def is_non_increasing(ts_list):
    # returns True if some ts[i] <= ts[i-1]
    for i in range(1, len(ts_list)):
        if ts_list[i] <= ts_list[i - 1]:
            return True
    return False


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--in", dest="inbag", required=True)
    p.add_argument("--topic", default="/event_camera/events")
    p.add_argument(
        "--limit",
        type=int,
        default=20,
        help="max number of problematic packets to print",
    )
    args = p.parse_args()

    bag = rosbag.Bag(args.inbag, "r")
    count = 0
    total = 0
    duplicates_counter = Counter()

    for topic, msg, t in bag.read_messages(topics=[args.topic]):
        total += 1
        ts = [ts_tuple(ev) for ev in msg.events]
        if len(ts) == 0:
            continue
        if len(set(ts)) != len(ts) or is_non_increasing(ts):
            count += 1
            # count how many duplicates equal to first ts etc.
            duplicates_counter[len(set(ts)) - len(ts)] += 1
            if count <= args.limit:
                print(
                    "=== Packet #%d header.ts=%s events=%d unique_ts=%d"
                    % (
                        total,
                        str((msg.header.stamp.secs, msg.header.stamp.nsecs)),
                        len(ts),
                        len(set(ts)),
                    )
                )
                # print first 10 event timestamps
                for ev in msg.events[:10]:
                    print("  ev ts:", ev.ts.secs, ev.ts.nsecs)
                print("")
    bag.close()

    print("Checked %d packets, %d problematic packets found." % (total, count))
    print("Duplicates histogram (key = duplicates count):", duplicates_counter)


if __name__ == "__main__":
    main()
