# game_logic.py
import random
import json
import os
from questions import EASY_QUESTIONS, MEDIUM_QUESTIONS, HARD_QUESTIONS

MONEY_VALUES = [
    0,            # Q0: Starting point
    1000,         # Q1
    2000,         # Q2
    3000,         # Q3
    5000,         # Q4
    10000,        # Q5 (Safe Zone 1)
    20000,        # Q6
    40000,        # Q7
    80000,        # Q8
    160000,       # Q9
    320000,       # Q10 (Safe Zone 2)
    640000,       # Q11
    1250000,      # Q12
    2500000,      # Q13
    5000000,      # Q14
    10000000,     # Q15 (1 Crore)
    70000000      # Q16 (7 Crore Jackpot)
]

MONEY_STRINGS = [
    "₹0",
    "₹1,000",
    "₹2,000",
    "₹3,000",
    "₹5,000",
    "₹10,000",
    "₹20,000",
    "₹40,000",
    "₹80,000",
    "₹1,60,000",
    "₹3,20,000",
    "₹6,40,000",
    "₹12,50,000",
    "₹25 Lakh",
    "₹50 Lakh",
    "₹1 Crore",
    "₹7 Crore"
]

class GameState:
    def __init__(self):
        self.player_name = ""
        self.current_level = 1  # 1 to 16
        self.questions = []     # List of 16 selected question dicts
        self.flipped_questions_used = []  # To avoid repeating flipped questions
        
        self.lifelines = {
            "50_50": True,
            "audience_poll": True,
            "double_dip": True,
            "flip": True
        }
        
        # Double Dip state
        self.double_dip_active = False
        self.double_dip_wrong_attempts = 0
        self.double_dip_original_options = []
        
        # 50:50 active state for current question
        self.disabled_options_for_current = []

    def start_game(self, player_name):
        self.player_name = player_name
        self.current_level = 1
        self.lifelines = {
            "50_50": True,
            "audience_poll": True,
            "double_dip": True,
            "flip": True
        }
        self.double_dip_active = False
        self.double_dip_wrong_attempts = 0
        self.disabled_options_for_current = []
        self.flipped_questions_used = []
        
        # Select questions from pools (5 easy, 5 medium, 6 hard)
        easy_pool = random.sample(EASY_QUESTIONS, min(len(EASY_QUESTIONS), 5))
        medium_pool = random.sample(MEDIUM_QUESTIONS, min(len(MEDIUM_QUESTIONS), 5))
        hard_pool = random.sample(HARD_QUESTIONS, min(len(HARD_QUESTIONS), 6))
        
        self.questions = easy_pool + medium_pool + hard_pool

    def get_current_question(self):
        if 0 < self.current_level <= len(self.questions):
            return self.questions[self.current_level - 1]
        return None

    def get_time_limit(self):
        """Returns the timer limit in seconds for the current level."""
        if self.current_level <= 5:
            return 30
        elif self.current_level <= 10:
            return 45
        else:
            return None  # No time limit for Q11 onwards

    def use_50_50(self):
        if not self.lifelines["50_50"]:
            return None
        
        question = self.get_current_question()
        if not question:
            return None
            
        correct_ans = question["answer"]
        wrong_options = [opt for opt in question["options"] if opt != correct_ans]
        
        # Randomly choose 2 wrong options to remove
        options_to_remove = random.sample(wrong_options, 2)
        self.disabled_options_for_current = options_to_remove
        self.lifelines["50_50"] = False
        return options_to_remove

    def use_audience_poll(self):
        if not self.lifelines["50_50"] and not self.lifelines["audience_poll"]:
            # If 50:50 was already used, some options are disabled
            pass
            
        if not self.lifelines["audience_poll"]:
            return None
            
        question = self.get_current_question()
        if not question:
            return None
            
        correct_ans = question["answer"]
        options = question["options"]
        
        # Determine success probability of audience based on difficulty
        if self.current_level <= 5:
            correct_weight = 75  # Highly likely correct
        elif self.current_level <= 10:
            correct_weight = 55  # Medium difficulty
        else:
            correct_weight = 40  # Hard question, split votes
            
        poll = {}
        # Filter options that are disabled by 50:50
        active_options = [opt for opt in options if opt not in self.disabled_options_for_current]
        
        if len(active_options) == 2:
            # 50:50 used
            c_val = random.randint(correct_weight, 85)
            w_val = 100 - c_val
            for opt in options:
                if opt in self.disabled_options_for_current:
                    poll[opt] = 0
                elif opt == correct_ans:
                    poll[opt] = c_val
                else:
                    poll[opt] = w_val
        else:
            # All 4 options active
            remaining = 100 - correct_weight
            o1 = random.randint(0, remaining)
            remaining -= o1
            o2 = random.randint(0, remaining)
            remaining -= o2
            o3 = remaining
            
            wrong_weights = [o1, o2, o3]
            random.shuffle(wrong_weights)
            
            wrong_idx = 0
            for opt in options:
                if opt == correct_ans:
                    poll[opt] = correct_weight
                else:
                    poll[opt] = wrong_weights[wrong_idx]
                    wrong_idx += 1
                    
        self.lifelines["audience_poll"] = False
        return poll

    def use_flip(self):
        if not self.lifelines["flip"]:
            return None
            
        # Get pool based on current level
        if self.current_level <= 5:
            pool = EASY_QUESTIONS
        elif self.current_level <= 10:
            pool = MEDIUM_QUESTIONS
        else:
            pool = HARD_QUESTIONS
            
        # Filter out questions that are currently in the active game set
        active_q_texts = [q["question"] for q in self.questions] + self.flipped_questions_used
        available_pool = [q for q in pool if q["question"] not in active_q_texts]
        
        if not available_pool:
            # Fallback if pool is empty
            available_pool = [q for q in pool if q["question"] != self.get_current_question()["question"]]
            
        new_q = random.choice(available_pool)
        self.flipped_questions_used.append(new_q["question"])
        
        # Replace the current question
        self.questions[self.current_level - 1] = new_q
        self.lifelines["flip"] = False
        self.disabled_options_for_current = []  # Reset disabled options
        return new_q

    def use_double_dip(self):
        if not self.lifelines["double_dip"]:
            return False
            
        self.double_dip_active = True
        self.double_dip_wrong_attempts = 0
        self.double_dip_original_options = list(self.get_current_question()["options"])
        self.lifelines["double_dip"] = False
        return True

    def check_answer(self, selected_option):
        """
        Validates selected answer.
        Returns: (status_bool, action_str, detail)
        - (True, "correct", next_winnings_str)
        - (True, "jackpot", winnings_str)
        - (False, "double_dip_retry", wrong_option)
        - (False, "wrong", (safe_winnings_str, final_winnings_str))
        """
        question = self.get_current_question()
        if not question:
            return False, "error", "No active question"
            
        correct_ans = question["answer"]
        
        if selected_option == correct_ans:
            winnings = MONEY_VALUES[self.current_level]
            winnings_str = MONEY_STRINGS[self.current_level]
            
            # Double dip ends on success
            self.double_dip_active = False
            self.disabled_options_for_current = []
            
            if self.current_level == 16:
                # Won Jackpot!
                return True, "jackpot", winnings_str
            else:
                self.current_level += 1
                return True, "correct", winnings_str
        else:
            # Wrong answer path
            if self.double_dip_active and self.double_dip_wrong_attempts == 0:
                self.double_dip_wrong_attempts += 1
                return False, "double_dip_retry", selected_option
                
            # Game Over path
            self.double_dip_active = False
            safe_level = self.get_safe_level()
            safe_winnings_str = MONEY_STRINGS[safe_level]
            final_winnings_str = MONEY_STRINGS[self.current_level - 1]
            return False, "wrong", (safe_winnings_str, final_winnings_str)

    def walk_away(self):
        """Returns the current accumulated winnings when walking away."""
        winnings_index = self.current_level - 1
        return MONEY_STRINGS[winnings_index]

    def get_safe_level(self):
        """Returns the index of the highest safe zone reached."""
        if self.current_level > 10:
            return 10  # ₹3,20,000
        elif self.current_level > 5:
            return 5   # ₹10,000
        else:
            return 0   # ₹0

    def get_current_winnings_string(self):
        return MONEY_STRINGS[self.current_level - 1]


class LeaderboardManager:
    def __init__(self, filename="leaderboard.json"):
        # Put it in the same directory as the project
        self.filepath = os.path.join(os.path.dirname(os.path.abspath(__file__)), filename)
        self.scores = self.load_scores()

    def load_scores(self):
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return []
        return []

    def save_score(self, name, winnings_str):
        # We need to map the winnings_str to a numeric value for sorting
        val = self._convert_winnings_to_numeric(winnings_str)
        
        self.scores.append({
            "name": name,
            "winnings": winnings_str,
            "numeric_winnings": val
        })
        # Sort in descending order of numeric winnings
        self.scores.sort(key=lambda x: x["numeric_winnings"], reverse=True)
        # Keep top 10 scores
        self.scores = self.scores[:10]
        
        try:
            with open(self.filepath, "w", encoding="utf-8") as f:
                json.dump(self.scores, f, indent=4)
        except Exception as e:
            print(f"Error saving leaderboard: {e}")

    def _convert_winnings_to_numeric(self, winnings_str):
        # Clean the string and convert it to numeric values for sorting
        clean_str = winnings_str.replace("₹", "").replace(",", "").strip()
        if "Lakh" in clean_str:
            num = float(clean_str.replace("Lakh", "").strip()) * 100000
            return int(num)
        elif "Crore" in clean_str:
            num = float(clean_str.replace("Crore", "").strip()) * 10000000
            return int(num)
        else:
            try:
                return int(clean_str)
            except ValueError:
                return 0
