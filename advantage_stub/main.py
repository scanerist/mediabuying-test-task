from fastapi import FastAPI, Request

app = FastAPI(title="AdVantage stub")
_seen: list[dict] = []


@app.post("/api/v3/click/")
async def click(request: Request) -> dict:
    _seen.append(await request.json())
    return {"status": "accepted"}


@app.get("/__seen")
async def seen() -> dict:
    return {"count": len(_seen), "items": _seen}


@app.post("/__reset")
async def reset() -> dict:
    _seen.clear()
    return {"status": "reset"}
