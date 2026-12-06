import json, numpy as np
o = json.load(open("run2.json")); Z154, Z1, Z8 = o["Z154"], o["Z1"], o["Z8"]
for key, r in o["res"].items():
    n = len(r); print("\n==", key, n)
    for H in (5, 20, 60, 126, 252):
        la = np.mean([x[f"leader_ahead_{H}"] for x in r]); aa = np.mean([x[f"any_ahead_{H}"] for x in r])
        nsw = np.mean([x[f"nsw_{H}"] for x in r]); anysw = np.mean([x[f"nsw_{H}"] > 0 for x in r])
        lmh = np.array([x[f"loop_minus_hold_{H}"] for x in r]); lms = np.array([x[f"loop_minus_spy_{H}"] for x in r])
        tl = np.array([x[f"t_leader_{H}"] for x in r])
        print(f"H={H:3d} leader_ahead_of_SPY {la:.2f} | switches mean {nsw:.2f} P(>=1) {anysw:.2f} | loop-hold mean {lmh.mean():+.4f} P>0 {np.mean(lmh>0):.2f} | loop-SPY mean {lms.mean():+.4f} P>0 {np.mean(lms>0):.2f} | leader t>1.96 {np.mean(tl>Z1):.3f} t>Z8 {np.mean(tl>Z8):.3f} t>Z154 {np.mean(tl>Z154):.3f}")
    pk = np.array([x["peek_max_t"] for x in r]); print("peek (days60-252) any t>Z1", np.mean(pk > Z1), "Z8", np.mean(pk > Z8), "Z154", np.mean(pk > Z154))
    post = np.concatenate([x["post_switch_20d_diffs"] for x in r]); pre = np.concatenate([x["pre_switch_lead"] for x in r])
    if len(post): print("switch events with 20d follow-up", len(post), "pre-switch lead mean", pre.mean(), "post 20d new-old mean", post.mean(), "helped rate", np.mean(post > 0))
