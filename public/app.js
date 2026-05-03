const setupCard = document.getElementById("setupCard");
const quizCard = document.getElementById("quizCard");
const resultCard = document.getElementById("resultCard");

const jobTitleInput = document.getElementById("jobTitle");
const experienceSelect = document.getElementById("experienceLevel");
const startBtn = document.getElementById("startBtn");
const statusText = document.getElementById("statusText");

const questionTitle = document.getElementById("questionTitle");
const progressText = document.getElementById("progressText");
const questionPrompt = document.getElementById("questionPrompt");
const optionsContainer = document.getElementById("optionsContainer");
const saveNextBtn = document.getElementById("saveNextBtn");
const submitBtn = document.getElementById("submitBtn");

const scoreText = document.getElementById("scoreText");
const reviewContainer = document.getElementById("reviewContainer");

const state = {
  quizId: null,
  questions: [],
  currentIndex: 0,
  answers: {}
};

function setStatus(message, isError = false) {
  statusText.textContent = message;
  statusText.style.color = isError ? "#ef4444" : "#fbbf24";
}

async function api(path, body) {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body || {})
  });
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(payload?.error || "Request failed");
  }
  return payload;
}

function renderQuestion() {
  const q = state.questions[state.currentIndex];
  questionTitle.textContent = `Question ${state.currentIndex + 1}`;
  progressText.textContent = `${state.currentIndex + 1} / ${state.questions.length}`;
  questionPrompt.textContent = q.prompt;

  optionsContainer.innerHTML = "";
  q.options.forEach((option) => {
    const button = document.createElement("button");
    button.className = "option-btn";
    button.textContent = `${option.label}. ${option.text}`;
    if (state.answers[q.id] === option.label) {
      button.classList.add("active");
    }
    button.addEventListener("click", () => {
      state.answers[q.id] = option.label;
      renderQuestion();
    });
    optionsContainer.appendChild(button);
  });

  submitBtn.disabled = state.currentIndex !== state.questions.length - 1;
}

async function saveCurrentAnswer() {
  const q = state.questions[state.currentIndex];
  const selectedOption = state.answers[q.id];
  if (!selectedOption) {
    throw new Error("Please select an option before continuing.");
  }

  await api("/api/answer", {
    quizId: state.quizId,
    questionId: q.id,
    selectedOption
  });
}

startBtn.addEventListener("click", async () => {
  try {
    const jobTitle = jobTitleInput.value.trim();
    const experienceLevel = experienceSelect.value;
    if (!jobTitle || !experienceLevel) {
      setStatus("Please enter both job title and experience level.", true);
      return;
    }

    setStatus("Generating AI assessment...");
    startBtn.disabled = true;
    const result = await api("/api/generate-quiz", { jobTitle, experienceLevel });

    state.quizId = result.quizId;
    state.questions = result.questions;
    state.currentIndex = 0;
    state.answers = {};

    setupCard.classList.add("hidden");
    quizCard.classList.remove("hidden");
    renderQuestion();
  } catch (error) {
    setStatus(error.message, true);
  } finally {
    startBtn.disabled = false;
  }
});

saveNextBtn.addEventListener("click", async () => {
  try {
    await saveCurrentAnswer();
    if (state.currentIndex < state.questions.length - 1) {
      state.currentIndex += 1;
      renderQuestion();
    }
  } catch (error) {
    alert(error.message);
  }
});

submitBtn.addEventListener("click", async () => {
  try {
    await saveCurrentAnswer();
    const result = await api("/api/submit", { quizId: state.quizId });

    quizCard.classList.add("hidden");
    resultCard.classList.remove("hidden");
    scoreText.textContent = `Total: ${result.total} | Right: ${result.correct} | Wrong: ${result.wrong}`;

    reviewContainer.innerHTML = "";
    result.details.forEach((item, index) => {
      const div = document.createElement("div");
      div.className = "review-item";
      div.innerHTML = `
        <strong>Q${index + 1}:</strong> ${item.prompt}
        <div class="small">Your answer: ${item.selectedOption || "Not answered"} | Status: ${item.isCorrect ? "Correct" : "Wrong"}</div>
        <div class="small" id="answer-${item.questionId}"></div>
        <div class="small" id="explain-${item.questionId}"></div>
      `;

      const actions = document.createElement("div");
      actions.className = "review-actions";

      const revealBtn = document.createElement("button");
      revealBtn.textContent = "Show Correct Option";
      revealBtn.addEventListener("click", async () => {
        const reveal = await api("/api/reveal", {
          quizId: state.quizId,
          questionId: item.questionId
        });
        document.getElementById(`answer-${item.questionId}`).textContent =
          `Correct option: ${reveal.correctOption} (counted as wrong if revealed)`;
      });

      const explainBtn = document.createElement("button");
      explainBtn.textContent = "Show Explanation";
      explainBtn.addEventListener("click", async () => {
        const explain = await api("/api/explain", {
          quizId: state.quizId,
          questionId: item.questionId
        });
        document.getElementById(`explain-${item.questionId}`).textContent =
          `Explanation: ${explain.explanation}`;
      });

      actions.appendChild(revealBtn);
      actions.appendChild(explainBtn);
      div.appendChild(actions);
      reviewContainer.appendChild(div);
    });
  } catch (error) {
    alert(error.message);
  }
});
