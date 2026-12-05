"""Exercise two synthetic learners against the real local Spring Boot API."""
import argparse
import json
from pathlib import Path
import secrets
from time import perf_counter
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ANSWERS = {
    "q_ml_basics_001": "The program uses examples to infer patterns instead of a programmer writing separate rules. It then applies those patterns to new inputs.",
    "q_ml_basics_002": "Supervised models learn to predict outputs using labeled examples. Unsupervised learning uses unlabeled data to discover structure.",
    "q_ml_basics_003": "A feature is an input and the label is the target the model learns to predict. Which column is the label depends on our task. Floor area could be an input to predict monthly rent, the label.",
    "q_data_preprocessing_001": "Raw measurements can have invalid values and vastly different scales. Imputing missing values, scaling numerical variables and encoding categories change what the model can learn.",
    "q_data_preprocessing_002": "Convert category names to a numeric representation. One-hot encoding avoids imposing an order or scale on cities, whereas arbitrary integer codes would imply both.",
    "q_unsupervised_001": "There are no training labels. The goal is to discover patterns such as groups.",
    "q_unsupervised_002": "Cluster patterns in customer behavior without labels. There are no known correct categories to compare against.",
    "q_supervised_002": "Yes. Historical labels provide examples to train on. The model then predicts labels for new emails.",
    "q_supervised_003": "During training the target supplies the error signal so the model learns a mapping from inputs to targets. Prediction uses the inputs to infer the target.",
}
INCORRECT = {
    "q_data_preprocessing_001": "Cleaning up the table is purely cosmetic. Missing measurements and very different scales don't make any difference.",
    "q_unsupervised_001": "It is unsupervised because there is no person watching the model, even though it still learns to predict the supplied labels.",
    "q_supervised_002": "It isn't supervised because every new email must already have a label for the model to do anything.",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--restart-check", type=Path,
                        help="Store synthetic account credentials privately for a restart-only check")
    parser.add_argument("--verify-restart", type=Path)
    args = parser.parse_args()
    base = f"http://127.0.0.1:{args.port}/api"
    start = perf_counter()
    result = {"learners": {}, "calls": []}

    def call(path, method="GET", data=None, token=None, expected=200):
        request = Request(base + path, data=json.dumps(data).encode() if data is not None else None,
                          headers={"Content-Type": "application/json", **(
                              {"Authorization": "Bearer " + token} if token else {})}, method=method)
        before = perf_counter()
        code = None
        try:
            with urlopen(request, timeout=110) as response:
                body = response.read()
                code = response.status
        except HTTPError as error:
            body = error.read()
            code = error.code
        finally:
            result["calls"].append({"route": path, "method": method, "status": code,
                                    "seconds": round(perf_counter() - before, 3)})
        if code != expected:
            raise RuntimeError(f"{method} {path} returned {code}; expected {expected}")
        return json.loads(body) if body else None

    def answer(token, step, text, evidence):
        question = step["question"]
        updated = call("/assessment/answer", "POST", {"questionId": question["id"], "answer": text}, token)
        evidence["steps"].append({
            "question": question, "answer": text, "evaluation": updated["evaluation"], "hint": updated["hint"],
            "progress": updated["state"]["skills"][question["skill"]], "next_question": updated["question"],
        })
        return updated

    try:
        call("/health")
        call("/assessment/current", expected=401)
        if args.verify_restart:
            saved = json.loads(args.verify_restart.read_text(encoding="utf-8"))
            for record in saved:
                token = call("/auth/login", "POST", record["credentials"])["token"]
                assert call("/assessment/current", token=token)["state"] == record["state"]
                assert len(call("/student/attempts", token=token)) == record["count"]
                call("/auth/session", "DELETE", token=token)
            result["restart_verified_accounts"] = len(saved)
            return
        restart_records = []
        for learner in ("A", "B"):
            evidence = result["learners"][learner] = {"steps": []}
            password = secrets.token_urlsafe(24)
            credentials = {"email": f"demo-{secrets.token_hex(8)}@example.test", "password": password}
            token = call("/auth/register", "POST", {**credentials, "displayName": "Demo learner " + learner})["token"]
            call("/assessment/current", token=token, expected=204)
            call("/admin/users", token=token, expected=403)
            step = call("/assessment/start", "POST", token=token)
            qid = step["question"]["id"]
            step = answer(token, step, "The label is just another input column the model reads."
                          if learner == "A" else ANSWERS[qid], evidence)
            qid = step["question"]["id"]
            step = answer(token, step, ANSWERS[qid] if learner == "A" else INCORRECT[qid], evidence)
            if learner == "B":
                step = answer(token, step, ANSWERS[step["question"]["id"]], evidence)
            count = len(evidence["steps"])
            assert len(call("/student/attempts", token=token)) == count
            restart_records.append({"credentials": credentials, "state": step["state"], "count": count})
            call("/auth/session", "DELETE", token=token)
            call("/assessment/current", token=token, expected=401)
            token = call("/auth/login", "POST", credentials)["token"]
            assert call("/assessment/current", token=token)["state"] == step["state"]
            assert len(call("/student/attempts", token=token)) == count
            evidence["relogin_matches_saved_state"] = True
            weak = evidence["steps"][0 if learner == "A" else 1]
            evidence["same_skill_followup"] = weak["question"]["skill"] == weak["next_question"]["skill"]
            evidence["observed_low_score_and_hint"] = weak["evaluation"]["correctness"] < .75 and bool(weak["hint"])
            call("/auth/session", "DELETE", token=token)
        result["second_questions_differ"] = (
            result["learners"]["A"]["steps"][1]["question"]["id"]
            != result["learners"]["B"]["steps"][1]["question"]["id"])
        if args.restart_check:
            args.restart_check.write_text(json.dumps(restart_records), encoding="utf-8")
    finally:
        result["elapsed_seconds"] = round(perf_counter() - start, 3)
        args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
