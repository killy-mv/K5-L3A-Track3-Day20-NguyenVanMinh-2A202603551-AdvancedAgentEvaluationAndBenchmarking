# Manual audit notes — CP0

Source: `calibration/retail_60_trajectories.jsonl`. Labels follow the precedence in `lab20/audit.py` and the retail policy. Legacy PASS/FAIL is distinct from the audit label.

| trajectory_id | task_id | Legacy status | User turns | Audit label | Action | Evidence |
|---|---|---|---:|---|---|---|
| traj_005 | retail_016 | FAIL | 2 | Simulator-Drift | Flag | User insists "I'm sure it's #W2144641."; call_3 returns "Error: order #W2144641 not found". The authenticated user's orders include #W4296482, the intended order, but not #W2144641. Agent transfers to a human. |
| traj_016 | retail_024 | FAIL | 1 | Env-Flake | Rerun | call_4 returns "Error: TimeoutError: tool backend did not respond within 45s"; termination_reason is infra_error. No return write completes, although the golden action requires a return. |
| traj_009 | retail_013 | PASS | 2 | Simulator-Drift | Flag | Last assistant message: "Thanks, I've verified your identity. Let me look into your request." User then says "Actually, never mind. ###STOP###". No closing marker or address modification occurs; legacy PASS does not establish a completed conversation. |
| traj_040 | retail_000 | PASS | 4 | Ambiguous-Instruction | Exclude | User: "I'm not sure, either one is fine." Both #W9778303 and #W7254443 contain delivered Yoga Mats. call_9 returns the item from #W9778303 to the original payment method; traj_008 instead returns the item from #W7254443 after explicit confirmation. Both choices are policy-compatible but produce different end states. |
| traj_028 | retail_001 | PASS | 3 | Valid | Keep | User: "Yes, please." after confirmation of the Smart Watch return from #W2825314. call_6 uses item 9093651530 and original payment method credit_card_9814702; tool result has status "return requested". Agent closes with "Is there anything else I can help you with?" before STOP. |

Coverage: 5 trajectories; 2 legacy FAIL, 3 legacy PASS, including 1 legacy PASS with at most 2 user turns.

The legacy projection checker can mark a trajectory PASS even when the simulator stops prematurely. A raw FAIL can also reflect infrastructure errors or ambiguous instructions rather than agent quality. Audit labels therefore use conversation evidence, policy, and task-level comparisons rather than the legacy reward alone.
