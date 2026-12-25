from fastapi import FastAPI

app = FastAPI()

@app.get("/add")
def add_numbers():
    return {"result": 10 + 20}