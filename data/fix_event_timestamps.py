#!/usr/bin/env python3
import rosbag
import argparse
from copy import deepcopy


def fix_event_timestamps(msg, eps_ns):
    """Fix timestamps in a dvs_msgs/EventArray to be strictly increasing.
    Returns (msg_fixed, fixed_flag, log_dict)"""
    events = msg.events
    n = len(events)

    if n <= 1:
        return msg, False, None

    # Extract timestamps as integer pairs
    ts = [(int(e.ts.secs), int(e.ts.nsecs)) for e in events]

    fixed = False
    new_ts = []

    prev_s, prev_ns = ts[0]
    new_ts.append([prev_s, prev_ns])

    for s, ns in ts[1:]:
        if s < prev_s or (s == prev_s and ns <= prev_ns):
            fixed = True
            # bump timestamp forward
            bumped_ns = prev_ns + eps_ns
            bumped_s = prev_s
            if bumped_ns >= 1_000_000_000:
                bumped_s += bumped_ns // 1_000_000_000
                bumped_ns = bumped_ns % 1_000_000_000
            new_ts.append([bumped_s, bumped_ns])
            prev_s, prev_ns = bumped_s, bumped_ns
        else:
            new_ts.append([s, ns])
            prev_s, prev_ns = s, ns

    if not fixed:
        return msg, False, None

    # Copy & apply fixed timestamps
    msg2 = deepcopy(msg)
    for ev, (s, ns) in zip(msg2.events, new_ts):
        ev.ts.secs = int(s)
        ev.ts.nsecs = int(ns)

    # prepare logging info
    log_info = {
        "original_first": ts[0],
        "original_last": ts[-1],
        "fixed_first": (new_ts[0][0], new_ts[0][1]),
        "fixed_last": (new_ts[-1][0], new_ts[-1][1]),
        "num_events": n,
        "num_duplicates": len(ts) - len(set(ts)),
    }

    return msg2, True, log_info


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--in", dest="inbag", required=True)
    p.add_argument("--out", dest="outbag", required=True)
    p.add_argument("--topic", default="/dvs/events")
    p.add_argument(
        "--eps_ns",
        type=int,
        default=1000,
        help="Timestamp bump (ns) for resolving duplicates. Default 1000 ns = 1 µs.",
    )
    p.add_argument(
        "--log_every", type=int, default=200, help="Print progress every N messages."
    )
    args = p.parse_args()

    inbag = rosbag.Bag(args.inbag, "r")
    outbag = rosbag.Bag(args.outbag, "w")

    total_msgs = 0
    fixed_msgs = 0
    fixed_events_total = 0

    print("=== Starting timestamp repair ===")
    print(" Input bag:", args.inbag)
    print(" Output bag:", args.outbag)
    print(" Event topic:", args.topic)
    print(" eps_ns:", args.eps_ns)
    print("---------------------------------\n")

    for topic, msg, t in inbag.read_messages():
        total_msgs += 1

        if total_msgs % args.log_every == 0:
            print(f"[progress] processed {total_msgs} messages...")

        if topic == args.topic:
            fixed_msg, was_fixed, log_info = fix_event_timestamps(msg, args.eps_ns)

            if was_fixed:
                fixed_msgs += 1
                fixed_events_total += log_info["num_events"]

                print("---- FIXED EVENT PACKET ----")
                print(
                    f" packet time:      {msg.header.stamp.secs}.{msg.header.stamp.nsecs:09d}"
                )
                print(f" num events:       {log_info['num_events']}")
                print(f" duplicate events: {log_info['num_duplicates']}")
                print(f" original first:   {log_info['original_first']}")
                print(f" original last:    {log_info['original_last']}")
                print(f" fixed first:      {log_info['fixed_first']}")
                print(f" fixed last:       {log_info['fixed_last']}")
                print("-------------------------------\n")

                outbag.write(topic, fixed_msg, t)
            else:
                outbag.write(topic, msg, t)
        else:
            outbag.write(topic, msg, t)

    inbag.close()
    outbag.close()

    print("\n=========== SUMMARY ===========")
    print(f" Total messages read:       {total_msgs}")
    print(f" Fixed event packets:       {fixed_msgs}")
    print(f" Total events altered:      {fixed_events_total}")
    print(" Output bag written to:", args.outbag)
    print("================================")


if __name__ == "__main__":
    main()


"""
python3 fix_event_timestamps.py \
    --in micro1_2_merged.bag \
    --out micro1_2_fixed.bag \
    --topic /dvs/events \
    --eps_ns 1 \
    --log_every 1000
"""
