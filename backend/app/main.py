from fastapi import FastAPI

app = FastAPI(title="Adaptive Learning API")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
