const tabs = document.querySelectorAll(".tab");
const ratePanel = document.getElementById("rate-panel");
const anglePanel = document.getElementById("angle-panel");

// F11 переключает полноэкранный режим, Escape возвращает обычное окно.
document.addEventListener("keydown", (event) => {
    if (event.key === "F11") {
        event.preventDefault();
        window.electronWindow?.toggleFullscreen();
    } else if (event.key === "Escape") {
        window.electronWindow?.exitFullscreen();
    }
});

// Переключение подрежимов PID.
tabs.forEach((tab) => {
    tab.addEventListener("click", () => {
        const selectedTab = tab.dataset.tab;
        const currentTab = document.querySelector(".tab.active")?.dataset.tab;
        if (selectedTab === currentTab) return;

        tabs.forEach((item) => {
            const active = item === tab;
            item.classList.toggle("active", active);
            item.setAttribute("aria-selected", String(active));
        });

        const incomingPanel = selectedTab === "rate" ? ratePanel : anglePanel;
        const outgoingPanel = selectedTab === "rate" ? anglePanel : ratePanel;
        outgoingPanel.classList.add("hidden");
        outgoingPanel.classList.remove("is-entering");
        incomingPanel.classList.add("hidden");
        incomingPanel.dataset.motionDirection = selectedTab === "angle" ? "from-right" : "from-left";
        incomingPanel.classList.remove("is-entering");
        incomingPanel.classList.remove("hidden");
        requestAnimationFrame(() => incomingPanel.classList.add("is-entering"));

        incomingPanel.lastElementChild.addEventListener("animationend", () => {
            incomingPanel.classList.remove("is-entering");
        }, { once: true });
    });
});

// Сохраняем выбранный вариант компоновки между запусками.
const environmentButtons = document.querySelectorAll(".environment-option");
function setEnvironment(environment) {
    document.body.dataset.environment = environment;
    environmentButtons.forEach((button) => {
        const active = button.dataset.environment === environment;
        button.classList.toggle("active", active);
        button.setAttribute("aria-pressed", String(active));
        button.setAttribute("aria-selected", String(active));
    });
    try { localStorage.setItem("kamikaze-environment", environment); } catch {}
}
let initialEnvironment = "dashboard";
try {
    const savedEnvironment = localStorage.getItem("kamikaze-environment");
    if (savedEnvironment === "engineering" || savedEnvironment === "dashboard") initialEnvironment = savedEnvironment;
} catch {}
setEnvironment(initialEnvironment);
environmentButtons.forEach((button) => button.addEventListener("click", () => setEnvironment(button.dataset.environment)));

// Разделы, которые пока не реализованы, показывают аккуратную заглушку.
const workspaceButtons = document.querySelectorAll(".workspace-card");
const pidWorkspace = document.getElementById("pid-workspace");
const placeholder = document.getElementById("workspace-placeholder");
const placeholderTitle = document.getElementById("placeholder-title");
const workspaceNames = { charts: "Телеметрия", simulator: "Симулятор стабилизации", blackbox: "Анализ чёрного ящика" };
const clickTimers = new WeakMap();
workspaceButtons.forEach((button) => {
    button.addEventListener("click", () => {
        button.classList.remove("is-clicked");
        void button.offsetWidth;
        button.classList.add("is-clicked");
        clearTimeout(clickTimers.get(button));
        clickTimers.set(button, setTimeout(() => button.classList.remove("is-clicked"), 500));

        const selected = button.dataset.workspace;
        workspaceButtons.forEach((item) => item.classList.toggle("active", item === button));
        const isPid = selected === "pid";
        pidWorkspace.classList.toggle("hidden", !isPid);
        placeholder.classList.toggle("hidden", isPid);
        if (!isPid) placeholderTitle.textContent = workspaceNames[selected];
    });
});
const linkAxesCheckbox = document.getElementById("link-axes-checkbox");
const pidPanels = document.querySelectorAll(".pid-panel");

function updateAxisLinking() {
    pidPanels.forEach((panel) => {
        const cards = [...panel.querySelectorAll(".pid-card")];
        const masterInputs = [...(cards[0]?.querySelectorAll("input") ?? [])];

        cards.forEach((card, cardIndex) => {
            const linked = linkAxesCheckbox.checked && cardIndex > 0;
            card.classList.toggle("is-linked-slave", linked);
            card.querySelectorAll("input").forEach((input) => {
                input.disabled = linked;
                input.setAttribute("aria-disabled", String(linked));
            });
            card.querySelector(".axis-link-badge")?.classList.toggle("is-visible", linked);
        });

        if (linkAxesCheckbox.checked) {
            cards.slice(1).forEach((card) => {
                const targetInputs = card.querySelectorAll("input");
                masterInputs.forEach((input, index) => {
                    if (targetInputs[index]) targetInputs[index].value = input.value;
                });
            });
        }
    });

    try { localStorage.setItem("kamikaze-linked-axes", String(linkAxesCheckbox.checked)); } catch {}
}

pidPanels.forEach((panel) => {
    const cards = [...panel.querySelectorAll(".pid-card")];
    const masterInputs = cards[0]?.querySelectorAll("input") ?? [];
    masterInputs.forEach((input, inputIndex) => {
        input.addEventListener("input", () => {
            if (!linkAxesCheckbox.checked) return;
            cards.slice(1).forEach((card) => {
                const linkedInput = card.querySelectorAll("input")[inputIndex];
                if (linkedInput) linkedInput.value = input.value;
            });
        });
    });
});

try { linkAxesCheckbox.checked = localStorage.getItem("kamikaze-linked-axes") === "true"; } catch {}
linkAxesCheckbox.addEventListener("change", updateAxisLinking);
updateAxisLinking();
