# Final demo build (14 Dec)

## What was added, by slide
| Slide | Promise | Where |
|---|---|---|
| 3, 6 | Learner model tracks misconceptions | `SkillProgress.misconceptions` / `resolvedMisconceptions`; shown on the skill map |
| 4 | Repeat until enough evidence | Stop rule: 12 questions per round, or every skill seen and no estimate uncertain (`ASSESSMENT_BUDGET`) |
| 7 | score = weakness + uncertainty + importance + info value − repetition | `ScoredSelection` (`ASSESSMENT_POLICY=score`); breakdown returned and shown |
| 8 | Teaching agent, then re-assess | Typed lessons start from the learner's answer; weak skill gets up to two follow-ups |
| 9 | GenAI question generation | Model drafts a question, backend validates it and decides when (`QUESTION_GENERATION`); tagged "AI-generated" |
| 11 | Ground lessons in vetted material | Misconception corrections use the catalogue's vetted misconception notes |
| 11 | Transparency | Old → new estimate, why the next question, score terms |
| 11 | Writing style / fluency | `eval/fluency_probe.py` |

## Run locally (Mac)
```bash
cd backend
mvn -B verify                      # all tests, including FinalPromisesTest
export SPRING_PROFILES_ACTIVE=final
export MODEL_API_URL=https://api.groq.com/openai/v1/chat/completions
export MODEL_NAME=openai/gpt-oss-120b
export MODEL_API_KEY=...           # your Groq key
mvn spring-boot:run
# second terminal
npm --prefix frontend run dev
```
To show question generation live, also `export QUESTION_GENERATION=remediation` (every follow-up is model-written).

## Render
Set `SPRING_PROFILES_ACTIVE=final`. Delete (or update) any `ASSESSMENT_POLICY`, `TEACHING_POLICY`,
`MASTERY_UPDATE_POLICY`, `MODEL_ASSESSMENT_STYLE`, `CATALOG_VERSION` variables already set there,
because environment variables override the profile. Open the site 10 minutes before the talk (free tier sleeps).

## Fluency probe
```bash
python eval/fluency_probe.py                   # plan only
python eval/fluency_probe.py --allow-network   # ~100 Groq calls, ~10 min; writes eval/fluency/summary.md
```

## Demo script (two learners)
1. Learner A answers clustering badly ("K-means is supervised because we choose k"): misconception correction, follow-up on clustering, misconception shown on the skill map.
2. Learner A answers the follow-up well: estimate goes up, misconception moves to "Corrected".
3. Learner B answers regression badly: different questions and a different lesson type.
4. Point at "Why this next question" and the score terms each time.

## Limitations to state
No learner pilot (learning gain, generic-tutor baseline, real-learner skill error); answers in the grader study are LLM-written;
adaptive selection did not beat matched baselines in simulation; generated questions carry model-written rubrics.
