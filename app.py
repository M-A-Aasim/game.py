# app.py
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from typing import Optional

from game_logic import GameState, LeaderboardManager, MONEY_STRINGS, MONEY_VALUES

app = FastAPI(title="Kaun Banega Crorepati - Web App")

# Mount Static Files and Templates
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# Initialize global game state & leaderboard
state = GameState()
leaderboard = LeaderboardManager()

class AnswerPayload(BaseModel):
    option: str

def get_client_question():
    q = state.get_current_question()
    if not q:
        return None
    return {
        "question": q["question"],
        "options": q["options"],
        "disabled_options": state.disabled_options_for_current
    }

# --- PAGE ROUTE ---
@app.get("/", response_class=HTMLResponse)
def index_page(request: Request):
    return templates.TemplateResponse(request, "index.html", {})

# --- REST API ENDPOINTS ---

@app.post("/api/start")
def start_game(name: Optional[str] = "Player"):
    player_name = name.strip() if name else "Player"
    state.start_game(player_name)
    return {
        "status": "success",
        "player_name": state.player_name,
        "current_level": state.current_level,
        "question": get_client_question(),
        "time_limit": state.get_time_limit(),
        "money_strings": MONEY_STRINGS,
        "current_winnings": "₹0"
    }

@app.get("/api/question")
def get_question():
    q = get_client_question()
    if not q:
        raise HTTPException(status_code=400, detail="No game in progress or game completed.")
    return {
        "status": "success",
        "current_level": state.current_level,
        "question": q,
        "time_limit": state.get_time_limit(),
        "current_winnings": state.get_current_winnings_string()
    }

@app.post("/api/lock")
def lock_answer(payload: AnswerPayload):
    if not state.get_current_question():
        raise HTTPException(status_code=400, detail="No active question.")
        
    status_correct, action, detail = state.check_answer(payload.option)
    
    if status_correct:
        # Correct answer pathway
        if action == "jackpot":
            leaderboard.save_score(state.player_name, detail)
            return {
                "status": "jackpot",
                "prize": detail,
                "player_name": state.player_name
            }
        else:
            return {
                "status": "correct",
                "prize": detail,
                "next_level": state.current_level
            }
    else:
        # Wrong answer or double dip retry pathway
        if action == "double_dip_retry":
            return {
                "status": "double_dip_retry",
                "wrong_option": detail
            }
        else:
            safe_winnings, final_winnings = detail
            leaderboard.save_score(state.player_name, safe_winnings)
            return {
                "status": "wrong",
                "correct_answer": state.get_current_question()["answer"],
                "safe_prize": safe_winnings,
                "final_prize": final_winnings
            }

@app.post("/api/lifeline/5050")
def use_5050():
    if not state.lifelines["50_50"]:
        return JSONResponse(status_code=400, content={"detail": "50:50 already used."})
        
    removed = state.use_50_50()
    if not removed:
        return JSONResponse(status_code=400, content={"detail": "Could not execute lifeline."})
        
    return {
        "status": "success",
        "removed": removed
    }

@app.post("/api/lifeline/poll")
def use_poll():
    if not state.lifelines["audience_poll"]:
        return JSONResponse(status_code=400, content={"detail": "Audience Poll already used."})
        
    poll = state.use_audience_poll()
    if not poll:
        return JSONResponse(status_code=400, content={"detail": "Could not execute lifeline."})
        
    return {
        "status": "success",
        "poll": poll
    }

@app.post("/api/lifeline/flip")
def use_flip():
    if not state.lifelines["flip"]:
        return JSONResponse(status_code=400, content={"detail": "Flip question already used."})
        
    new_q = state.use_flip()
    if not new_q:
        return JSONResponse(status_code=400, content={"detail": "Could not execute lifeline."})
        
    return {
        "status": "success",
        "question": get_client_question(),
        "time_limit": state.get_time_limit()
    }

@app.post("/api/lifeline/double_dip")
def use_double_dip():
    if not state.lifelines["double_dip"]:
        return JSONResponse(status_code=400, content={"detail": "Double Dip already used."})
        
    success = state.use_double_dip()
    return {"status": "success" if success else "error"}

@app.post("/api/quit")
def quit_game():
    winnings = state.walk_away()
    leaderboard.save_score(state.player_name, winnings)
    return {
        "status": "success",
        "winnings": winnings
    }

@app.post("/api/timeout")
def timeout_game():
    safe_level = state.get_safe_level()
    safe_winnings = MONEY_STRINGS[safe_level]
    leaderboard.save_score(state.player_name, safe_winnings)
    return {
        "status": "timeout",
        "safe_prize": safe_winnings
    }

@app.get("/api/leaderboard")
def get_leaderboard():
    return leaderboard.load_scores()
