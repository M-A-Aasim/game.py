# main.py
import tkinter as tk
from tkinter import ttk, messagebox
import threading
import time
import os

from game_logic import GameState, LeaderboardManager, MONEY_STRINGS, MONEY_VALUES

try:
    import winsound
except ImportError:
    winsound = None

# Custom sound player using native Windows winsound in background threads
class SoundPlayer:
    @staticmethod
    def _play_beep(freq, duration):
        if winsound:
            try:
                winsound.Beep(freq, duration)
            except Exception:
                pass

    def play_tick(self):
        threading.Thread(target=self._play_beep, args=(1800, 100), daemon=True).start()

    def play_correct(self):
        def sequence():
            for f in [523, 659, 784, 1046]:
                self._play_beep(f, 150)
                time.sleep(0.05)
        threading.Thread(target=sequence, daemon=True).start()

    def play_wrong(self):
        def sequence():
            for f in [330, 220, 147, 110]:
                self._play_beep(f, 250)
        threading.Thread(target=sequence, daemon=True).start()

    def play_lock(self):
        threading.Thread(target=self._play_beep, args=(440, 300), daemon=True).start()

    def play_lifeline(self):
        def sequence():
            self._play_beep(880, 100)
            time.sleep(0.05)
            self._play_beep(1320, 100)
        threading.Thread(target=sequence, daemon=True).start()


class KBCQuizApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Kaun Banega Crorepati - Quiz Game")
        self.geometry("1100x680")
        self.resizable(False, False)
        
        # KBC color theme
        self.BG_MAIN = "#030c24"         # Deep midnight blue
        self.BG_CARD = "#07153b"         # Navy blue for panels/buttons
        self.BG_HOVER = "#112351"        # Lighter blue for hover
        self.COLOR_GOLD = "#d4af37"      # Accent gold
        self.COLOR_WHITE = "#ffffff"     # General text
        self.COLOR_AMBER = "#ff8c00"     # Locked answer / warning
        self.COLOR_GREEN = "#008000"     # Correct answer
        self.COLOR_RED = "#b22222"       # Wrong answer
        self.COLOR_DISABLED = "#222222"  # Inactive items

        self.configure(bg=self.BG_MAIN)

        self.sound = SoundPlayer()
        self.game = GameState()
        self.leaderboard = LeaderboardManager()

        # Timer control properties
        self.timer_running = False
        self.time_left = 0
        self.timer_thread = None

        # UI State variables
        self.selected_option = None
        self.lock_button_active = False

        # Container frame for screens
        self.container = tk.Frame(self, bg=self.BG_MAIN)
        self.container.pack(fill="both", expand=True)

        self.show_main_menu()

    def clear_container(self):
        self.stop_timer()
        for widget in self.container.winfo_children():
            widget.destroy()

    # --- SCREEN NAVIGATION ---

    def show_main_menu(self):
        self.clear_container()

        # Outer background canvas for KBC logo effect
        canvas = tk.Canvas(self.container, width=1100, height=680, bg=self.BG_MAIN, highlightthickness=0)
        canvas.pack(fill="both", expand=True)

        # Draw a beautiful layered circular logo on the canvas
        cx, cy = 550, 200
        canvas.create_oval(cx - 150, cy - 150, cx + 150, cy + 150, fill=self.BG_CARD, outline=self.COLOR_GOLD, width=6)
        canvas.create_oval(cx - 130, cy - 130, cx + 130, cy + 130, fill="", outline="#00ffff", width=2)
        canvas.create_text(cx, cy - 40, text="KAUN BANEGA", fill=self.COLOR_WHITE, font=("Helvetica", 20, "bold"))
        canvas.create_text(cx, cy + 10, text="CROREPATI", fill=self.COLOR_GOLD, font=("Helvetica", 32, "bold"))
        canvas.create_text(cx, cy + 50, text="QUIZ GAME", fill="#00ffff", font=("Helvetica", 14, "italic"))

        # Entry for player name
        entry_frame = tk.Frame(self.container, bg=self.BG_MAIN)
        canvas.create_window(cx, 400, window=entry_frame)

        tk.Label(entry_frame, text="ENTER YOUR NAME:", font=("Helvetica", 12, "bold"), fg=self.COLOR_GOLD, bg=self.BG_MAIN).pack(pady=5)
        self.name_entry = tk.Entry(entry_frame, font=("Helvetica", 14), width=20, justify="center", bg=self.BG_CARD, fg=self.COLOR_WHITE, insertbackground=self.COLOR_WHITE, highlightbackground=self.COLOR_GOLD, highlightthickness=1)
        self.name_entry.pack(pady=5)
        self.name_entry.insert(0, "Player")

        # Custom Styled Buttons
        btn_frame = tk.Frame(self.container, bg=self.BG_MAIN)
        canvas.create_window(cx, 520, window=btn_frame)

        self.create_styled_button(btn_frame, "START GAME", self.start_game_flow).pack(pady=8)
        self.create_styled_button(btn_frame, "LEADERBOARD", self.show_leaderboard_screen).pack(pady=8)
        self.create_styled_button(btn_frame, "EXIT GAME", self.destroy).pack(pady=8)

    def create_styled_button(self, parent, text, command):
        """Creates a custom stylized flat button matching the game's aesthetics."""
        btn = tk.Button(
            parent, text=text, font=("Helvetica", 12, "bold"),
            bg=self.BG_CARD, fg=self.COLOR_GOLD, activebackground=self.BG_HOVER,
            activeforeground=self.COLOR_WHITE, bd=1, relief="solid",
            highlightthickness=0, width=18, height=1, cursor="hand2", command=command
        )
        btn.bind("<Enter>", lambda e: btn.configure(bg=self.COLOR_GOLD, fg=self.BG_MAIN))
        btn.bind("<Leave>", lambda e: btn.configure(bg=self.BG_CARD, fg=self.COLOR_GOLD))
        return btn

    def start_game_flow(self):
        player_name = self.name_entry.get().strip()
        if not player_name:
            player_name = "Player"
        self.game.start_game(player_name)
        self.show_game_screen()

    def show_game_screen(self):
        self.clear_container()
        self.selected_option = None
        self.lock_button_active = False

        # --- LEFT SIDE PANEL (Main Gameplay) ---
        left_panel = tk.Frame(self.container, bg=self.BG_MAIN)
        left_panel.pack(side="left", fill="both", expand=True, padx=20, pady=10)

        # 1. Top Lifelines Header
        lifeline_frame = tk.LabelFrame(left_panel, text="LIFELINES", font=("Helvetica", 10, "bold"), fg=self.COLOR_GOLD, bg=self.BG_MAIN, labelanchor="n", padx=10, pady=5)
        lifeline_frame.pack(fill="x", pady=10)

        self.lifeline_buttons = {}
        lifeline_configs = [
            ("50:50", "50_50", self.trigger_50_50),
            ("Audience Poll", "audience_poll", self.trigger_audience_poll),
            ("Double Dip", "double_dip", self.trigger_double_dip),
            ("Flip Question", "flip", self.trigger_flip_question)
        ]

        for name, key, cmd in lifeline_configs:
            btn = tk.Button(
                lifeline_frame, text=name, font=("Helvetica", 11, "bold"),
                bg=self.BG_CARD, fg=self.COLOR_WHITE, activebackground=self.BG_HOVER,
                activeforeground=self.COLOR_GOLD, bd=1, relief="ridge",
                padx=15, pady=5, cursor="hand2", command=cmd
            )
            # If used already, disable/dim
            if not self.game.lifelines[key]:
                btn.configure(state="disabled", bg=self.COLOR_DISABLED, fg="#555555")
            btn.pack(side="left", expand=True, padx=10, pady=5)
            self.lifeline_buttons[key] = btn

        # 2. Main Game Canvas (Question & Options)
        self.game_canvas = tk.Canvas(left_panel, width=800, height=450, bg=self.BG_MAIN, highlightthickness=0)
        self.game_canvas.pack(fill="both", expand=True)

        # Draw Question and Options grids dynamically
        self.render_question_and_options()

        # 3. Action Panel (Quit, Lock, Status info)
        action_frame = tk.Frame(left_panel, bg=self.BG_MAIN)
        action_frame.pack(fill="x", pady=10)

        self.quit_game_btn = tk.Button(
            action_frame, text="QUIT / WALK AWAY", font=("Helvetica", 12, "bold"),
            bg=self.COLOR_RED, fg=self.COLOR_WHITE, activebackground=self.BG_HOVER,
            activeforeground=self.COLOR_WHITE, bd=1, relief="solid",
            width=20, height=1, cursor="hand2", command=self.trigger_walk_away
        )
        self.quit_game_btn.pack(side="left", padx=10)

        self.status_lbl = tk.Label(action_frame, text="Select an option and click LOCK ANSWER", font=("Helvetica", 11, "italic"), fg=self.COLOR_GOLD, bg=self.BG_MAIN)
        self.status_lbl.pack(side="left", fill="x", expand=True)

        self.lock_btn = tk.Button(
            action_frame, text="LOCK ANSWER", font=("Helvetica", 12, "bold"),
            bg=self.COLOR_DISABLED, fg="#555555", state="disabled", bd=1, relief="solid",
            width=18, height=1, cursor="hand2", command=self.lock_answer_selection
        )
        self.lock_btn.pack(side="right", padx=10)

        # --- RIGHT SIDE PANEL (Money Tree Sidebar) ---
        self.right_panel = tk.Frame(self.container, bg=self.BG_CARD, width=250, bd=2, relief="groove")
        self.right_panel.pack(side="right", fill="both", padx=10, pady=10)
        self.render_money_tree()

        # Start timer for current question
        self.start_timer_flow()

    # --- CUSTOM CANVAS DRAWINGS (KBC Theme Visuals) ---

    def render_question_and_options(self):
        self.game_canvas.delete("all")
        question_data = self.game.get_current_question()
        if not question_data:
            return

        # 1. Draw Question Box
        # Centered at x=400, y=90, width=640, height=100
        self.draw_kbc_box(self.game_canvas, 80, 40, 720, 140, self.BG_CARD, self.COLOR_GOLD, "question_box")
        
        # Wrapped question text inside the box
        self.game_canvas.create_text(
            400, 90, text=question_data["question"], fill=self.COLOR_WHITE,
            font=("Helvetica", 14, "bold"), width=580, justify="center", tags="question_text"
        )

        # 2. Draw Options (A, B, C, D)
        # Position grids
        self.option_coords = {
            "A": (80, 180, 390, 240),
            "B": (410, 180, 720, 240),
            "C": (80, 260, 390, 320),
            "D": (410, 260, 720, 320)
        }

        self.option_tags = {}
        for opt_key, coords in self.option_coords.items():
            x1, y1, x2, y2 = coords
            opt_idx = ord(opt_key) - ord("A")
            opt_text = question_data["options"][opt_idx]
            
            # Determine color state (e.g. if disabled by 50:50)
            if opt_text in self.game.disabled_options_for_current:
                bg = self.COLOR_DISABLED
                fg = "#555555"
                outline = "#333333"
                active = False
            else:
                bg = self.BG_CARD
                fg = self.COLOR_WHITE
                outline = self.COLOR_GOLD
                active = True

            # Draw the box shape
            tag_name = f"opt_{opt_key}"
            self.option_tags[opt_key] = tag_name
            self.draw_kbc_box(self.game_canvas, x1, y1, x2, y2, bg, outline, tag_name)

            # Draw the option text
            full_text = f"{opt_key}: {opt_text}" if active else ""
            self.game_canvas.create_text(
                (x1+x2)/2, (y1+y2)/2, text=full_text, fill=fg,
                font=("Helvetica", 12, "bold"), tags=f"text_{opt_key}"
            )

            # Bind mouse actions if option is active
            if active:
                self.setup_option_bindings(tag_name, opt_key, opt_text)

        # 3. Draw Timer Frame (Empty placeholder for timer coordinates)
        # Center x=400, y=380
        self.draw_timer_placeholder()

    def draw_kbc_box(self, canvas, x1, y1, x2, y2, bg_color, border_color, tag):
        """Draws the elongated hexagon diamond shape signature to KBC."""
        h = y2 - y1
        tip = 15
        points = [
            x1, y1 + h/2,
            x1 + tip, y1,
            x2 - tip, y1,
            x2, y1 + h/2,
            x2 - tip, y2,
            x1 + tip, y2
        ]
        canvas.create_polygon(points, fill=bg_color, outline=border_color, width=2, tags=tag)

    def setup_option_bindings(self, tag, opt_key, opt_text):
        # Hover effect
        self.game_canvas.tag_bind(tag, "<Enter>", lambda e: self.highlight_option(opt_key, True))
        self.game_canvas.tag_bind(tag, "<Leave>", lambda e: self.highlight_option(opt_key, False))
        self.game_canvas.tag_bind(f"text_{opt_key}", "<Enter>", lambda e: self.highlight_option(opt_key, True))
        self.game_canvas.tag_bind(f"text_{opt_key}", "<Leave>", lambda e: self.highlight_option(opt_key, False))

        # Selection Click
        self.game_canvas.tag_bind(tag, "<Button-1>", lambda e: self.select_option(opt_key, opt_text))
        self.game_canvas.tag_bind(f"text_{opt_key}", "<Button-1>", lambda e: self.select_option(opt_key, opt_text))

    def highlight_option(self, opt_key, is_hover):
        # If this option is currently selected/locked, don't override hover color
        if self.selected_option == opt_key:
            return
            
        color = self.BG_HOVER if is_hover else self.BG_CARD
        border = self.COLOR_WHITE if is_hover else self.COLOR_GOLD
        tag = self.option_tags[opt_key]
        
        self.game_canvas.itemconfig(tag, fill=color, outline=border)

    def select_option(self, opt_key, opt_text):
        # Prevent clicks if timer has expired or Double Dip locked options
        if self.game.double_dip_active and opt_text in self.game.disabled_options_for_current:
            return

        # De-select previous option visual
        if self.selected_option and self.selected_option != opt_key:
            prev_tag = self.option_tags[self.selected_option]
            self.game_canvas.itemconfig(prev_tag, fill=self.BG_CARD, outline=self.COLOR_GOLD)

        self.selected_option = opt_key
        # Highlight selected option in Amber/Orange
        tag = self.option_tags[opt_key]
        self.game_canvas.itemconfig(tag, fill=self.COLOR_AMBER, outline=self.COLOR_WHITE)

        # Enable Lock Answer button
        self.lock_btn.configure(state="normal", bg=self.COLOR_GOLD, fg=self.BG_MAIN)
        self.status_lbl.configure(text=f"Option {opt_key} selected. Click LOCK ANSWER to lock.", fg=self.COLOR_WHITE)

    # --- TIMER SYSTEM ---

    def draw_timer_placeholder(self):
        cx, cy, r = 400, 385, 42
        # Outline circles
        self.game_canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill=self.BG_CARD, outline=self.COLOR_GOLD, width=3, tags="timer_bg")
        self.game_canvas.create_oval(cx - r + 4, cy - r + 4, cx + r - 4, cy + r - 4, fill="", outline="#00ffff", width=1, tags="timer_inner")
        # Text inside timer
        self.game_canvas.create_text(cx, cy, text="", fill=self.COLOR_WHITE, font=("Helvetica", 18, "bold"), tags="timer_text")

    def start_timer_flow(self):
        self.stop_timer()
        limit = self.game.get_time_limit()
        if limit is None:
            # Infinite timer (Hard levels Q11+)
            self.game_canvas.itemconfig("timer_text", text="∞")
            self.game_canvas.delete("timer_arc")
            return

        self.time_left = limit
        self.timer_running = True
        self.update_timer_visual()
        self.timer_thread = threading.Thread(target=self.run_timer_loop, daemon=True)
        self.timer_thread.start()

    def run_timer_loop(self):
        while self.timer_running and self.time_left > 0:
            time.sleep(1.0)
            if not self.timer_running:
                break
            self.time_left -= 1
            
            # Sound ticking
            if self.time_left <= 10:
                self.sound.play_tick()
            
            # Update visuals on main thread
            self.after(0, self.update_timer_visual)

        if self.time_left <= 0 and self.timer_running:
            self.after(0, self.handle_timer_expiry)

    def update_timer_visual(self):
        if not self.timer_running:
            return

        # Update text
        self.game_canvas.itemconfig("timer_text", text=str(self.time_left))

        # Update color arc representing remaining time proportion
        limit = self.game.get_time_limit()
        if not limit:
            return

        angle = (self.time_left / limit) * 360
        self.game_canvas.delete("timer_arc")
        
        # Color transition (Green -> Orange -> Red)
        if self.time_left > limit * 0.5:
            arc_color = self.COLOR_GREEN
        elif self.time_left > limit * 0.2:
            arc_color = self.COLOR_AMBER
        else:
            arc_color = self.COLOR_RED

        cx, cy, r = 400, 385, 38
        self.game_canvas.create_arc(
            cx - r, cy - r, cx + r, cy + r, start=90, extent=-angle,
            outline=arc_color, width=4, style="arc", tags="timer_arc"
        )

    def stop_timer(self):
        self.timer_running = False
        if self.timer_thread and self.timer_thread.is_alive():
            # Wait for thread to terminate safely
            pass

    def handle_timer_expiry(self):
        self.stop_timer()
        self.sound.play_wrong()
        messagebox.showinfo("TIME UP!", "Time is up! You failed to answer within the limit.")
        
        # Game over, calculate drop back winnings
        safe_level = self.game.get_safe_level()
        safe_winnings = MONEY_STRINGS[safe_level]
        
        # Save score and end game
        self.leaderboard.save_score(self.game.player_name, safe_winnings)
        self.show_game_over_screen(False, f"Time Up! You drop to safe zone winnings: {safe_winnings}", safe_winnings)

    # --- SIDEBAR MONEY TREE ---

    def render_money_tree(self):
        for widget in self.right_panel.winfo_children():
            widget.destroy()

        header = tk.Label(self.right_panel, text="MONEY TREE", font=("Helvetica", 12, "bold"), fg=self.COLOR_GOLD, bg=self.BG_CARD)
        header.pack(pady=10)

        # Money tree frame rendering bottom-to-top (Level 16 at top, Level 1 at bottom)
        tree_frame = tk.Frame(self.right_panel, bg=self.BG_CARD)
        tree_frame.pack(fill="both", expand=True, padx=10, pady=5)

        for lvl in range(16, 0, -1):
            val_str = MONEY_STRINGS[lvl]
            is_active = (self.game.current_level == lvl)
            
            # Highlight safe levels
            is_safe = (lvl in [5, 10, 16])
            
            bg_color = self.COLOR_GOLD if is_active else self.BG_CARD
            fg_color = self.BG_MAIN if is_active else (self.COLOR_WHITE if is_safe else "#b0c4de")
            font_weight = "bold" if (is_active or is_safe) else "normal"
            
            label_text = f"➤ {lvl}: {val_str}" if is_active else f"  {lvl}: {val_str}"
            
            lbl = tk.Label(
                tree_frame, text=label_text, font=("Helvetica", 10, font_weight),
                fg=fg_color, bg=bg_color, anchor="w", padx=10, pady=2
            )
            # Add safe point indicator
            if is_safe and not is_active:
                lbl.configure(fg=self.COLOR_GOLD)
                
            lbl.pack(fill="x", pady=1)

    # --- LIFELINES TRIGGERS ---

    def trigger_50_50(self):
        self.sound.play_lifeline()
        removed_options = self.game.use_50_50()
        if not removed_options:
            return
            
        self.lifeline_buttons["50_50"].configure(state="disabled", bg=self.COLOR_DISABLED, fg="#555555")
        
        # Gray out and clear removed options from screen
        for opt_text in removed_options:
            for opt_key in ["A", "B", "C", "D"]:
                opt_idx = ord(opt_key) - ord("A")
                curr_q = self.game.get_current_question()
                if curr_q["options"][opt_idx] == opt_text:
                    tag = self.option_tags[opt_key]
                    self.game_canvas.itemconfig(tag, fill=self.COLOR_DISABLED, outline="#333333")
                    self.game_canvas.itemconfig(f"text_{opt_key}", text="")
                    # Unbind events
                    self.game_canvas.tag_unbind(tag, "<Enter>")
                    self.game_canvas.tag_unbind(tag, "<Leave>")
                    self.game_canvas.tag_unbind(tag, "<Button-1>")
                    
        # Reset current selection if player selected a now-removed answer
        if self.selected_option:
            opt_idx = ord(self.selected_option) - ord("A")
            sel_text = self.game.get_current_question()["options"][opt_idx]
            if sel_text in removed_options:
                self.selected_option = None
                self.lock_btn.configure(state="disabled", bg=self.COLOR_DISABLED, fg="#555555")

    def trigger_audience_poll(self):
        self.sound.play_lifeline()
        poll_results = self.game.use_audience_poll()
        if not poll_results:
            return

        self.lifeline_buttons["audience_poll"].configure(state="disabled", bg=self.COLOR_DISABLED, fg="#555555")
        
        # Display Poll Result Modal Dialog
        self.show_audience_poll_chart(poll_results)

    def show_audience_poll_chart(self, poll):
        modal = tk.Toplevel(self)
        modal.title("Audience Poll Results")
        modal.geometry("450x380")
        modal.configure(bg=self.BG_MAIN)
        modal.resizable(False, False)
        modal.transient(self)
        modal.grab_set()

        # Canvas inside modal for bar charts
        tk.Label(modal, text="AUDIENCE POLL PERCENTAGES", font=("Helvetica", 14, "bold"), fg=self.COLOR_GOLD, bg=self.BG_MAIN).pack(pady=15)
        
        chart_canvas = tk.Canvas(modal, width=380, height=240, bg=self.BG_CARD, highlightthickness=1, highlightbackground=self.COLOR_GOLD)
        chart_canvas.pack(pady=10)

        # Draw columns (A, B, C, D)
        # Margin x = 40, width = 50, spacing = 40
        x_start = 45
        col_width = 45
        spacing = 40
        y_baseline = 200

        for idx, opt_key in enumerate(["A", "B", "C", "D"]):
            pct = poll.get(self.game.get_current_question()["options"][idx], 0)
            
            # height proportional to percentage
            col_height = int((pct / 100) * 160)
            x1 = x_start + idx * (col_width + spacing)
            y1 = y_baseline - col_height
            x2 = x1 + col_width
            y2 = y_baseline
            
            # Draw bar
            chart_canvas.create_rectangle(x1, y1, x2, y2, fill=self.COLOR_GOLD, outline=self.COLOR_WHITE, width=1)
            # Draw percentage text above bar
            chart_canvas.create_text((x1+x2)/2, y1 - 12, text=f"{pct}%", fill=self.COLOR_WHITE, font=("Helvetica", 10, "bold"))
            # Draw Option Label below bar
            chart_canvas.create_text((x1+x2)/2, y_baseline + 15, text=f"Option {opt_key}", fill=self.COLOR_GOLD, font=("Helvetica", 11, "bold"))

        tk.Button(
            modal, text="CLOSE", font=("Helvetica", 10, "bold"),
            bg=self.COLOR_RED, fg=self.COLOR_WHITE, cursor="hand2", padx=15,
            command=modal.destroy
        ).pack(pady=10)

    def trigger_double_dip(self):
        self.sound.play_lifeline()
        success = self.game.use_double_dip()
        if not success:
            return
            
        self.lifeline_buttons["double_dip"].configure(state="disabled", bg=self.COLOR_DISABLED, fg="#555555")
        
        # Display indicator
        self.status_lbl.configure(
            text="Double Dip activated! You have 2 attempts. Walk Away is disabled.",
            fg=self.COLOR_AMBER
        )
        # Disable walk away button during double dip
        self.quit_game_btn.configure(state="disabled", bg=self.COLOR_DISABLED, fg="#555555")

    def trigger_flip_question(self):
        self.sound.play_lifeline()
        new_q = self.game.use_flip()
        if not new_q:
            return
            
        self.lifeline_buttons["flip"].configure(state="disabled", bg=self.COLOR_DISABLED, fg="#555555")
        
        # Reset options selection and re-render game screen
        self.selected_option = None
        self.lock_btn.configure(state="disabled", bg=self.COLOR_DISABLED, fg="#555555")
        self.render_question_and_options()
        self.start_timer_flow()
        self.status_lbl.configure(text="Question Flipped! Select an option to lock.", fg=self.COLOR_GOLD)

    # --- ANSWER LOCK FLOW ---

    def lock_answer_selection(self):
        if not self.selected_option:
            return

        self.stop_timer()
        self.sound.play_lock()

        # Disable inputs while checking
        self.lock_btn.configure(state="disabled", bg=self.COLOR_DISABLED, fg="#555555")
        for opt_key in ["A", "B", "C", "D"]:
            tag = self.option_tags[opt_key]
            self.game_canvas.tag_unbind(tag, "<Button-1>")
            self.game_canvas.tag_unbind(f"text_{opt_key}", "<Button-1>")
            self.game_canvas.tag_unbind(tag, "<Enter>")
            self.game_canvas.tag_unbind(tag, "<Leave>")

        selected_key = self.selected_option
        opt_idx = ord(selected_key) - ord("A")
        selected_text = self.game.get_current_question()["options"][opt_idx]

        # Call game logic
        status, action, detail = self.game.check_answer(selected_text)

        if status:
            # Correct answer!
            # Highlight correct answer in green
            tag = self.option_tags[selected_key]
            self.game_canvas.itemconfig(tag, fill=self.COLOR_GREEN, outline=self.COLOR_WHITE)
            
            # Dynamic delay for suspense
            self.status_lbl.configure(text="Checking answer...", fg=self.COLOR_AMBER)
            self.after(1500, lambda: self.handle_correct_answer(action, detail))
        else:
            if action == "double_dip_retry":
                # Double dip first attempt wrong path
                # Highlight wrong answer in red
                tag = self.option_tags[selected_key]
                self.game_canvas.itemconfig(tag, fill=self.COLOR_RED, outline=self.COLOR_WHITE)
                
                # Register it in disabled options for current turn
                self.game.disabled_options_for_current.append(selected_text)
                
                self.after(1500, self.handle_double_dip_retry)
            else:
                # Wrong answer, Game Over!
                # Highlight locked answer in red, correct answer in green
                tag = self.option_tags[selected_key]
                self.game_canvas.itemconfig(tag, fill=self.COLOR_RED, outline=self.COLOR_WHITE)
                
                # Find correct option key
                correct_text = self.game.get_current_question()["answer"]
                correct_key = None
                for k in ["A", "B", "C", "D"]:
                    idx = ord(k) - ord("A")
                    if self.game.get_current_question()["options"][idx] == correct_text:
                        correct_key = k
                        break
                
                if correct_key:
                    c_tag = self.option_tags[correct_key]
                    self.game_canvas.itemconfig(c_tag, fill=self.COLOR_GREEN, outline=self.COLOR_WHITE)

                self.after(1800, lambda: self.handle_wrong_answer(detail))

    def handle_correct_answer(self, action, prize_won):
        self.sound.play_correct()
        
        if action == "jackpot":
            messagebox.showinfo("CORRECT!", f"CONGRATULATIONS! You answered the final question correctly and won the jackpot of {prize_won}!")
            self.leaderboard.save_score(self.game.player_name, prize_won)
            self.show_game_over_screen(True, "You became a Crorepati!", prize_won)
        else:
            messagebox.showinfo("CORRECT!", f"Correct Answer! You have won: {prize_won}")
            # Refresh screen for next question
            self.show_game_screen()

    def handle_double_dip_retry(self):
        self.sound.play_wrong()
        messagebox.showwarning("WRONG ATTEMPT!", "That option is incorrect! Since Double Dip is active, you have one more chance.")
        
        # Reset selected option
        self.selected_option = None
        self.lock_btn.configure(state="disabled", bg=self.COLOR_DISABLED, fg="#555555")
        
        # Re-enable inputs for the remaining options
        question_data = self.game.get_current_question()
        for opt_key in ["A", "B", "C", "D"]:
            opt_idx = ord(opt_key) - ord("A")
            opt_text = question_data["options"][opt_idx]
            
            # If not already wrong
            if opt_text not in self.game.disabled_options_for_current and opt_text not in self.game.flipped_questions_used:
                tag = self.option_tags[opt_key]
                # Rebind hover & click
                self.setup_option_bindings(tag, opt_key, opt_text)
        
        self.status_lbl.configure(text="Double Dip: Select another option to lock.", fg=self.COLOR_AMBER)
        # Restart timer from remaining time
        self.start_timer_flow()

    def handle_wrong_answer(self, details):
        self.sound.play_wrong()
        safe_winnings, final_winnings = details
        messagebox.showerror("INCORRECT!", f"Wrong Answer! The correct answer was: {self.game.get_current_question()['answer']}")
        
        # Save safe zone winnings to leaderboard
        self.leaderboard.save_score(self.game.player_name, safe_winnings)
        self.show_game_over_screen(False, f"Game Over! You dropped from {final_winnings} to {safe_winnings}.", safe_winnings)

    # --- WALK AWAY / QUIT ---

    def trigger_walk_away(self):
        # Walk away validation
        winnings = self.game.walk_away()
        confirm = messagebox.askyesno(
            "WALK AWAY?",
            f"Are you sure you want to quit/walk away? You will take home your current winnings: {winnings}."
        )
        if confirm:
            self.stop_timer()
            self.sound.play_wrong()
            self.leaderboard.save_score(self.game.player_name, winnings)
            self.show_game_over_screen(True, f"You chose to walk away with: {winnings}", winnings)

    # --- GAME OVER SCREEN ---

    def show_game_over_screen(self, is_win, message, prize_money):
        self.clear_container()

        # Canvas for game over screen
        canvas = tk.Canvas(self.container, width=1100, height=680, bg=self.BG_MAIN, highlightthickness=0)
        canvas.pack(fill="both", expand=True)

        cx, cy = 550, 200

        # Draw a beautiful trophy shape on the canvas if they won, or standard graphics
        if is_win:
            canvas.create_text(cx, cy - 30, text="CONGRATULATIONS!", fill=self.COLOR_GOLD, font=("Helvetica", 36, "bold"))
            canvas.create_text(cx, cy + 30, text=message.upper(), fill=self.COLOR_WHITE, font=("Helvetica", 16, "bold"))
            
            # Gold trophy representation
            canvas.create_rectangle(cx - 30, cy + 90, cx + 30, cy + 150, fill=self.COLOR_GOLD, outline=self.COLOR_WHITE, width=2)
            canvas.create_oval(cx - 50, cy + 70, cx + 50, cy + 110, fill=self.COLOR_GOLD, outline=self.COLOR_WHITE, width=2)
        else:
            canvas.create_text(cx, cy - 30, text="GAME OVER", fill=self.COLOR_RED, font=("Helvetica", 36, "bold"))
            canvas.create_text(cx, cy + 30, text=message.upper(), fill=self.COLOR_WHITE, font=("Helvetica", 14, "bold"))

        # Prize Money display panel
        panel_frame = tk.Frame(self.container, bg=self.BG_CARD, bd=2, relief="groove", padx=30, pady=20)
        canvas.create_window(cx, 420, window=panel_frame)

        tk.Label(panel_frame, text="FINAL EARNINGS", font=("Helvetica", 12, "bold"), fg=self.COLOR_GOLD, bg=self.BG_CARD).pack()
        tk.Label(panel_frame, text=prize_money, font=("Helvetica", 28, "bold"), fg=self.COLOR_WHITE, bg=self.BG_CARD).pack(pady=10)
        tk.Label(panel_frame, text=f"Player: {self.game.player_name}", font=("Helvetica", 11, "italic"), fg="#a0c4de", bg=self.BG_CARD).pack()

        # Action Buttons
        btn_frame = tk.Frame(self.container, bg=self.BG_MAIN)
        canvas.create_window(cx, 560, window=btn_frame)

        self.create_styled_button(btn_frame, "PLAY AGAIN", self.start_game_flow).pack(side="left", padx=15)
        self.create_styled_button(btn_frame, "MAIN MENU", self.show_main_menu).pack(side="left", padx=15)

    # --- LEADERBOARD SCREEN ---

    def show_leaderboard_screen(self):
        self.clear_container()

        canvas = tk.Canvas(self.container, width=1100, height=680, bg=self.BG_MAIN, highlightthickness=0)
        canvas.pack(fill="both", expand=True)

        cx, cy = 550, 100
        canvas.create_text(cx, cy, text="LEADERBOARD - TOP EARNERS", fill=self.COLOR_GOLD, font=("Helvetica", 28, "bold"))

        # Create high score table
        table_frame = tk.Frame(self.container, bg=self.BG_CARD, bd=2, relief="ridge", padx=20, pady=20)
        canvas.create_window(cx, 340, window=table_frame)

        # Table Header
        tk.Label(table_frame, text="Rank", font=("Helvetica", 12, "bold"), fg=self.COLOR_GOLD, bg=self.BG_CARD, width=8, anchor="center").grid(row=0, column=0, pady=5)
        tk.Label(table_frame, text="Player Name", font=("Helvetica", 12, "bold"), fg=self.COLOR_GOLD, bg=self.BG_CARD, width=25, anchor="w").grid(row=0, column=1, pady=5)
        tk.Label(table_frame, text="Winnings", font=("Helvetica", 12, "bold"), fg=self.COLOR_GOLD, bg=self.BG_CARD, width=20, anchor="e").grid(row=0, column=2, pady=5)

        # Divider line
        divider = tk.Frame(table_frame, height=2, bg=self.COLOR_GOLD, bd=0)
        divider.grid(row=1, column=0, columnspan=3, sticky="we", pady=5)

        # Retrieve scores
        scores = self.leaderboard.load_scores()
        
        if not scores:
            tk.Label(table_frame, text="No high scores recorded yet. Be the first!", font=("Helvetica", 11, "italic"), fg=self.COLOR_WHITE, bg=self.BG_CARD).grid(row=2, column=0, columnspan=3, pady=15)
        else:
            for idx, entry in enumerate(scores[:8]):
                row_idx = idx + 2
                rank_str = f"#{idx+1}"
                name = entry["name"]
                winnings = entry["winnings"]

                # Formatting styles
                fg_col = self.COLOR_GOLD if idx == 0 else self.COLOR_WHITE
                font_wt = "bold" if idx < 3 else "normal"

                tk.Label(table_frame, text=rank_str, font=("Helvetica", 11, font_wt), fg=fg_col, bg=self.BG_CARD, width=8, anchor="center").grid(row=row_idx, column=0, pady=4)
                tk.Label(table_frame, text=name, font=("Helvetica", 11, font_wt), fg=fg_col, bg=self.BG_CARD, width=25, anchor="w").grid(row=row_idx, column=1, pady=4)
                tk.Label(table_frame, text=winnings, font=("Helvetica", 11, font_wt), fg=fg_col, bg=self.BG_CARD, width=20, anchor="e").grid(row=row_idx, column=2, pady=4)

        # Back Button
        btn_frame = tk.Frame(self.container, bg=self.BG_MAIN)
        canvas.create_window(cx, 580, window=btn_frame)
        self.create_styled_button(btn_frame, "BACK TO MENU", self.show_main_menu).pack()


if __name__ == "__main__":
    app = KBCQuizApp()
    app.mainloop()
