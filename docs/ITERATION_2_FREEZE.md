# Iteration 2 frozen selection policy

Development decision recorded before any frozen-profile run on 2 December 2026.

The first candidate used up to two immediate follow-ups for estimates below 0.75. At budget 12, added SD 0.12, stationary development profiles gave recall 0.630, MAE 0.147 and 10.524 unique skills. The revised candidate permits one early follow-up on a newly observed eligible skill below the 0.60 gate that blocks an unanswered descendant. It selects eligible first observations, then one explicitly diagnostic probe per unassessed blocked target, then eligible practice. Diagnostic answers never invoke tutoring. Probes rank by observed weak prerequisite count, difficulty and ID. Eligible practice favors the weakest estimate.

The revised candidate attained recall 0.669, MAE 0.138 and 11.163 unique skills, using 12.000 questions with zero instructional bypasses. Original adaptive reached recall 0.259, MAE 0.210 and 5.215 skills. Under the same diagnostic permissions, fixed and random reached 0.722 and 0.715 recall. Recency was tied with the candidate. Beta smoothing raised recall to 0.736 at MAE 0.224. Retain the arithmetic mean and the original uncertainty heuristic. Retain one early foundation follow-up to support remediation and measure its cost with the no-follow-up ablation.

The grader remains separately configurable. Keep the original grader as the demo default unless approved data justify promotion. Local authored probes establish engineering behavior only.
