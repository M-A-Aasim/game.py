// script.js

// --- WEB AUDIO API SOUND GENERATOR ---
class SoundSynth {
    constructor() {
        this.ctx = null;
    }

    init() {
        if (!this.ctx) {
            this.ctx = new (window.AudioContext || window.webkitAudioContext)();
        }
    }

    playTone(freq, type, duration, slideToFreq = null) {
        try {
            this.init();
            if (this.ctx.state === 'suspended') {
                this.ctx.resume();
            }
            const osc = this.ctx.createOscillator();
            const gain = this.ctx.createGain();
            
            osc.type = type;
            osc.frequency.setValueAtTime(freq, this.ctx.currentTime);
            
            if (slideToFreq) {
                osc.frequency.exponentialRampToValueAtTime(slideToFreq, this.ctx.currentTime + duration);
            }
            
            gain.gain.setValueAtTime(0.12, this.ctx.currentTime);
            gain.gain.exponentialRampToValueAtTime(0.001, this.ctx.currentTime + duration);
            
            osc.connect(gain);
            gain.connect(this.ctx.destination);
            
            osc.start();
            osc.stop(this.ctx.currentTime + duration);
        } catch (e) {
            console.log("Audio not supported or blocked: ", e);
        }
    }

    playTick() {
        this.playTone(1800, 'square', 0.05);
    }

    playLock() {
        this.playTone(220, 'sine', 0.4, 580);
    }

    playCorrect() {
        this.init();
        const delay = 100;
        this.playTone(523.25, 'sine', 0.15); // C5
        setTimeout(() => this.playTone(659.25, 'sine', 0.15), delay); // E5
        setTimeout(() => this.playTone(783.99, 'sine', 0.15), delay * 2); // G5
        setTimeout(() => this.playTone(1046.50, 'sine', 0.35), delay * 3); // C6
    }

    playWrong() {
        this.init();
        this.playTone(220, 'sawtooth', 0.2);
        setTimeout(() => this.playTone(165, 'sawtooth', 0.2), 150);
        setTimeout(() => this.playTone(110, 'sawtooth', 0.4), 300);
    }

    playLifeline() {
        this.init();
        this.playTone(880, 'sine', 0.1);
        setTimeout(() => this.playTone(1320, 'sine', 0.2), 80);
    }
}

const synth = new SoundSynth();

// --- STATE MANAGEMENT ---
let gameState = {
    playerName: "Player",
    currentLevel: 1,
    questionData: null,
    timeLimit: 30,
    timeLeft: 30,
    timerInterval: null,
    selectedOption: null,
    doubleDipActive: false,
    moneyStrings: []
};

// --- DOM ELEMENTS ---
const screens = {
    welcome: document.getElementById('welcome-screen'),
    game: document.getElementById('game-screen'),
    leaderboard: document.getElementById('leaderboard-screen'),
    gameover: document.getElementById('gameover-screen')
};

// --- NAVIGATION ---
function showScreen(screenKey) {
    stopTimer();
    Object.keys(screens).forEach(key => {
        screens[key].classList.remove('active');
    });
    screens[screenKey].classList.add('active');
}

// --- INITIALIZE & EVENT BINDINGS ---
document.addEventListener('DOMContentLoaded', () => {
    // Menu actions
    document.getElementById('start-btn').addEventListener('click', () => {
        synth.init(); // Initialize audio context on click
        const nameInput = document.getElementById('player-name').value;
        startNewGame(nameInput);
    });

    document.getElementById('show-leaderboard-btn').addEventListener('click', () => {
        synth.playLifeline();
        loadLeaderboard();
        showScreen('leaderboard');
    });

    document.getElementById('back-to-menu-btn').addEventListener('click', () => {
        synth.playLifeline();
        showScreen('welcome');
    });

    // Game Option Actions
    const optionCards = document.querySelectorAll('.option-card');
    optionCards.forEach(card => {
        card.addEventListener('click', () => {
            if (card.classList.contains('disabled')) return;
            selectOption(card.getAttribute('data-option'));
        });
    });

    // Gameplay Controls
    document.getElementById('lock-btn').addEventListener('click', lockSelectedAnswer);
    document.getElementById('walkaway-btn').addEventListener('click', walkAwayFromGame);
    
    // Lifelines
    document.getElementById('ll-5050').addEventListener('click', use5050Lifeline);
    document.getElementById('ll-poll').addEventListener('click', useAudiencePollLifeline);
    document.getElementById('ll-doubledip').addEventListener('click', useDoubleDipLifeline);
    document.getElementById('ll-flip').addEventListener('click', useFlipLifeline);
    
    // Modal Close
    document.getElementById('close-poll-btn').addEventListener('click', () => {
        synth.playLifeline();
        document.getElementById('poll-modal').classList.remove('active');
        // Restart timer if active
        if (gameState.timeLimit !== null && gameState.timeLeft > 0) {
            startTimer();
        }
    });

    // Game Over redirects
    document.getElementById('play-again-btn').addEventListener('click', () => {
        startNewGame(gameState.playerName);
    });
    document.getElementById('menu-btn').addEventListener('click', () => {
        showScreen('welcome');
    });
});

// --- CORE GAME CONTROLS ---

async function startNewGame(name) {
    try {
        const response = await fetch(`/api/start?name=${encodeURIComponent(name)}`, { method: 'POST' });
        const data = await response.json();
        
        if (data.status === 'success') {
            gameState.playerName = data.player_name;
            gameState.currentLevel = data.current_level;
            gameState.questionData = data.question;
            gameState.timeLimit = data.time_limit;
            gameState.moneyStrings = data.money_strings;
            gameState.doubleDipActive = false;
            
            enableAllLifelines();
            renderMoneyTree();
            renderQuestion();
            showScreen('game');
        }
    } catch (e) {
        console.error("Error starting game: ", e);
    }
}

function selectOption(optionKey) {
    if (gameState.doubleDipActive && document.getElementById(`opt-${optionKey}`).classList.contains('wrong')) {
        return; // Click blocked on already failed option
    }

    gameState.selectedOption = optionKey;
    
    // Reset selection indicators
    document.querySelectorAll('.option-card').forEach(card => {
        if (!card.classList.contains('disabled') && !card.classList.contains('wrong')) {
            card.classList.remove('selected');
        }
    });
    
    // Select targeted option
    document.getElementById(`opt-${optionKey}`).classList.add('selected');
    
    // Enable Lock button
    const lockBtn = document.getElementById('lock-btn');
    lockBtn.classList.remove('disabled');
    lockBtn.removeAttribute('disabled');
    document.getElementById('status-message').textContent = `Option ${optionKey} selected. Lock Answer.`;
}

async function lockSelectedAnswer() {
    if (!gameState.selectedOption) return;
    
    stopTimer();
    synth.playLock();
    
    // Disable click events on all options
    document.querySelectorAll('.option-card').forEach(card => {
        card.classList.add('disabled');
    });
    
    // Disable action buttons
    document.getElementById('lock-btn').classList.add('disabled');
    document.getElementById('lock-btn').setAttribute('disabled', 'true');
    document.getElementById('walkaway-btn').classList.add('disabled');
    document.getElementById('walkaway-btn').setAttribute('disabled', 'true');
    
    document.getElementById('status-message').textContent = "Verifying choice...";
    
    const selectedText = document.querySelector(`#opt-${gameState.selectedOption} .option-val`).textContent;
    
    try {
        const response = await fetch('/api/lock', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ option: selectedText })
        });
        const data = await response.json();
        
        setTimeout(() => {
            handleCheckAnswerResponse(data);
        }, 1500); // 1.5s suspense delay
        
    } catch (e) {
        console.error("Lock error: ", e);
    }
}

function handleCheckAnswerResponse(data) {
    const selectedKey = gameState.selectedOption;
    const card = document.getElementById(`opt-${selectedKey}`);
    
    if (data.status === 'correct' || data.status === 'jackpot') {
        synth.playCorrect();
        card.classList.remove('selected');
        card.classList.add('correct');
        
        setTimeout(() => {
            if (data.status === 'jackpot') {
                showGameOver(true, "CONGRATULATIONS!", "You won the Jackpot of 7 Crore!", data.prize);
            } else {
                alert(`Correct! You earned: ${data.prize}`);
                gameState.currentLevel = data.next_level;
                gameState.doubleDipActive = false;
                fetchNextQuestion();
            }
        }, 1500);
        
    } else if (data.status === 'double_dip_retry') {
        synth.playWrong();
        card.classList.remove('selected');
        card.classList.add('wrong');
        
        alert("Incorrect attempt! Since Double Dip is active, try one more time.");
        
        gameState.selectedOption = null;
        
        // Re-enable option cards that aren't already incorrect or disabled by 50:50
        document.querySelectorAll('.option-card').forEach(c => {
            const optVal = c.querySelector('.option-val').textContent;
            const isRemoved = gameState.questionData.disabled_options.includes(optVal);
            const isWrongGuess = c.classList.contains('wrong');
            
            if (!isRemoved && !isWrongGuess) {
                c.classList.remove('disabled');
            }
        });
        
        document.getElementById('status-message').textContent = "Double Dip: Make another selection.";
        startTimer(); // Resume countdown
        
    } else if (data.status === 'wrong') {
        synth.playWrong();
        card.classList.remove('selected');
        card.classList.add('wrong');
        
        // Highlight correct answer in green
        const correctText = data.correct_answer;
        document.querySelectorAll('.option-card').forEach(c => {
            if (c.querySelector('.option-val').textContent === correctText) {
                c.classList.add('correct');
            }
        });
        
        setTimeout(() => {
            alert(`Wrong Answer! The correct option was: ${correctText}`);
            showGameOver(false, "GAME OVER", `Winnings dropped from ${data.final_prize} to safe zone:`, data.safe_prize);
        }, 1500);
    }
}

async function fetchNextQuestion() {
    try {
        const response = await fetch('/api/question');
        const data = await response.json();
        
        if (data.status === 'success') {
            gameState.currentLevel = data.current_level;
            gameState.questionData = data.question;
            gameState.timeLimit = data.time_limit;
            
            renderMoneyTree();
            renderQuestion();
        }
    } catch (e) {
        console.error("Next question fetch error: ", e);
    }
}

async function walkAwayFromGame() {
    const confirmQuit = confirm("Are you sure you want to quit? You will take home your current winnings.");
    if (!confirmQuit) return;
    
    stopTimer();
    synth.playWrong();
    
    try {
        const response = await fetch('/api/quit', { method: 'POST' });
        const data = await response.json();
        
        if (data.status === 'success') {
            showGameOver(true, "WALKED AWAY", "You chose to quit and take home:", data.winnings);
        }
    } catch (e) {
        console.error("Walk away error: ", e);
    }
}

// --- TIMER CONTROLLER ---

function startTimer() {
    stopTimer();
    if (gameState.timeLimit === null) {
        document.getElementById('timer-text').textContent = "∞";
        document.getElementById('timer-progress').style.strokeDashoffset = "0";
        return;
    }
    
    gameState.timeLeft = gameState.timeLimit;
    updateTimerUI();
    
    gameState.timerInterval = setInterval(() => {
        gameState.timeLeft--;
        updateTimerUI();
        
        if (gameState.timeLeft <= 10 && gameState.timeLeft > 0) {
            synth.playTick();
        }
        
        if (gameState.timeLeft <= 0) {
            stopTimer();
            handleTimeout();
        }
    }, 1000);
}

function updateTimerUI() {
    const textEl = document.getElementById('timer-text');
    const circle = document.getElementById('timer-progress');
    
    textEl.textContent = gameState.timeLeft;
    
    const limit = gameState.timeLimit;
    const pct = gameState.timeLeft / limit;
    const offset = 282.7 * (1 - pct);
    circle.style.strokeDashoffset = offset;
    
    // Color thresholds
    if (pct > 0.5) {
        circle.style.stroke = "var(--color-green)";
    } else if (pct > 0.2) {
        circle.style.stroke = "var(--color-amber)";
    } else {
        circle.style.stroke = "var(--color-red)";
    }
}

function stopTimer() {
    if (gameState.timerInterval) {
        clearInterval(gameState.timerInterval);
        gameState.timerInterval = null;
    }
}

async function handleTimeout() {
    synth.playWrong();
    alert("TIME UP! You failed to submit an answer inside the limit.");
    
    try {
        const response = await fetch('/api/timeout', { method: 'POST' });
        const data = await response.json();
        
        showGameOver(false, "TIME EXPIRED", "You timed out and drop back to safe winnings:", data.safe_prize);
    } catch (e) {
        console.error("Timeout logic error: ", e);
    }
}

// --- LIFELINES ACTIONS ---

async function use5050Lifeline() {
    synth.playLifeline();
    try {
        const response = await fetch('/api/lifeline/5050', { method: 'POST' });
        const data = await response.json();
        
        if (data.status === 'success') {
            document.getElementById('ll-5050').setAttribute('disabled', 'true');
            
            const removed = data.removed;
            gameState.questionData.disabled_options = removed;
            
            // Disable elements on client DOM
            document.querySelectorAll('.option-card').forEach(card => {
                const text = card.querySelector('.option-val').textContent;
                if (removed.includes(text)) {
                    card.classList.add('disabled');
                    card.querySelector('.option-val').textContent = "";
                    card.querySelector('.option-label').textContent = "";
                }
            });
            
            // Reset selection if selected card got removed
            if (gameState.selectedOption) {
                const selVal = document.querySelector(`#opt-${gameState.selectedOption} .option-val`).textContent;
                if (selVal === "") {
                    gameState.selectedOption = null;
                    document.getElementById('lock-btn').classList.add('disabled');
                    document.getElementById('lock-btn').setAttribute('disabled', 'true');
                }
            }
        }
    } catch (e) {
        console.error("5050 error: ", e);
    }
}

async function useAudiencePollLifeline() {
    synth.playLifeline();
    stopTimer(); // Pause timer while modal is reading
    try {
        const response = await fetch('/api/lifeline/poll', { method: 'POST' });
        const data = await response.json();
        
        if (data.status === 'success') {
            document.getElementById('ll-poll').setAttribute('disabled', 'true');
            
            const poll = data.poll;
            const options = gameState.questionData.options;
            
            // Map percentages and animate columns inside modal
            options.forEach((optText, idx) => {
                const key = String.fromCharCode(65 + idx); // A, B, C, D
                const pct = poll[optText] || 0;
                
                const bar = document.getElementById(`bar-${key}`);
                bar.style.height = `${pct}%`;
                bar.querySelector('.poll-percentage').textContent = `${pct}%`;
            });
            
            // Launch overlay modal
            document.getElementById('poll-modal').classList.add('active');
        }
    } catch (e) {
        console.error("Poll error: ", e);
        startTimer();
    }
}

async function useDoubleDipLifeline() {
    synth.playLifeline();
    try {
        const response = await fetch('/api/lifeline/double_dip', { method: 'POST' });
        const data = await response.json();
        
        if (data.status === 'success') {
            document.getElementById('ll-doubledip').setAttribute('disabled', 'true');
            gameState.doubleDipActive = true;
            
            document.getElementById('walkaway-btn').classList.add('disabled');
            document.getElementById('walkaway-btn').setAttribute('disabled', 'true');
            
            document.getElementById('status-message').textContent = "Double Dip activated! Walk Away disabled.";
        }
    } catch (e) {
        console.error("Double dip error: ", e);
    }
}

async function useFlipLifeline() {
    synth.playLifeline();
    try {
        const response = await fetch('/api/lifeline/flip', { method: 'POST' });
        const data = await response.json();
        
        if (data.status === 'success') {
            document.getElementById('ll-flip').setAttribute('disabled', 'true');
            
            gameState.questionData = data.question;
            gameState.timeLimit = data.time_limit;
            gameState.selectedOption = null;
            
            document.getElementById('lock-btn').classList.add('disabled');
            document.getElementById('lock-btn').setAttribute('disabled', 'true');
            
            renderQuestion();
            document.getElementById('status-message').textContent = "Question flipped! Choose an option.";
        }
    } catch (e) {
        console.error("Flip error: ", e);
    }
}

// --- RENDER DOM VIEWS ---

function renderQuestion() {
    if (!gameState.questionData) return;
    
    // Reset classes and actions on Option cards
    document.querySelectorAll('.option-card').forEach(card => {
        card.className = "option-card";
        card.removeAttribute('disabled');
    });
    
    // Populate layout
    document.getElementById('question-text').textContent = gameState.questionData.question;
    
    const options = gameState.questionData.options;
    const labels = ["A", "B", "C", "D"];
    
    labels.forEach((label, idx) => {
        const card = document.getElementById(`opt-${label}`);
        card.querySelector('.option-label').textContent = `${label}:`;
        card.querySelector('.option-val').textContent = options[idx];
    });
    
    // Disable options previously registered as removed if loaded after flipped
    const removed = gameState.questionData.disabled_options || [];
    document.querySelectorAll('.option-card').forEach(card => {
        const text = card.querySelector('.option-val').textContent;
        if (removed.includes(text)) {
            card.classList.add('disabled');
            card.querySelector('.option-val').textContent = "";
            card.querySelector('.option-label').textContent = "";
        }
    });

    gameState.selectedOption = null;
    
    // Reset action panels
    document.getElementById('lock-btn').classList.add('disabled');
    document.getElementById('lock-btn').setAttribute('disabled', 'true');
    
    if (!gameState.doubleDipActive) {
        document.getElementById('walkaway-btn').classList.remove('disabled');
        document.getElementById('walkaway-btn').removeAttribute('disabled');
    }
    
    document.getElementById('status-message').textContent = "Select an option and click LOCK ANSWER.";
    
    startTimer();
}

function renderMoneyTree() {
    const listEl = document.getElementById('money-tree');
    listEl.innerHTML = "";
    
    // Show 16 levels in reverse (jackpot Q16 down to Q1)
    for (let lvl = 16; lvl >= 1; lvl--) {
        const str = gameState.moneyStrings[lvl] || "";
        const div = document.createElement('div');
        div.className = "money-level";
        
        if (gameState.currentLevel === lvl) {
            div.classList.add('active');
        }
        
        const isSafe = [5, 10].includes(lvl);
        const isJackpot = lvl === 16;
        
        if (isJackpot) div.classList.add('jackpot');
        else if (isSafe) div.classList.add('safe');
        
        div.innerHTML = `
            <span class="level-num">${lvl === 16 ? "★" : lvl}:</span>
            <span class="level-val">${str}</span>
        `;
        listEl.appendChild(div);
    }
}

function enableAllLifelines() {
    const lifelines = ['5050', 'poll', 'doubledip', 'flip'];
    lifelines.forEach(ll => {
        const btn = document.getElementById(`ll-${ll}`);
        btn.removeAttribute('disabled');
    });
}

// --- GAMEOVER VIEW ---

function showGameOver(isWin, title, subtitle, prizeMoney) {
    document.getElementById('gameover-title').textContent = title;
    document.getElementById('gameover-message').textContent = subtitle;
    document.getElementById('final-earnings-display').textContent = prizeMoney;
    document.getElementById('final-player-name').textContent = `Player: ${gameState.playerName}`;
    
    if (isWin) {
        document.getElementById('gameover-title').style.color = "var(--color-gold)";
    } else {
        document.getElementById('gameover-title').style.color = "var(--color-red)";
    }
    
    showScreen('gameover');
}

// --- LEADERBOARD VIEW ---

async function loadLeaderboard() {
    try {
        const response = await fetch('/api/leaderboard');
        const scores = await response.json();
        
        const body = document.getElementById('leaderboard-body');
        body.innerHTML = "";
        
        if (scores.length === 0) {
            body.innerHTML = `<tr><td colspan="3" style="font-style: italic;">No scores recorded yet. Be the first!</td></tr>`;
            return;
        }
        
        scores.forEach((entry, idx) => {
            const tr = document.createElement('tr');
            tr.innerHTML = `
                <td>#${idx + 1}</td>
                <td style="text-align: left; padding-left: 20px;">${entry.name}</td>
                <td style="text-align: right; padding-right: 20px; font-weight: bold; color: var(--color-gold);">${entry.winnings}</td>
            `;
            body.appendChild(tr);
        });
    } catch (e) {
        console.error("Leaderboard fetch error: ", e);
    }
}
