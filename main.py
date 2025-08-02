from fastapi import FastAPI, Request
from preprocess import preprocess_comment

app = FastAPI()

@app.post("/predict")
async def predict(request: Request):
    body = await request.json()
    comments = body.get("data", [])
    result = preprocess_comment(comments)
    return result

