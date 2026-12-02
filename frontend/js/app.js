const tabs = document.querySelectorAll(".tab");
const ratePanel = document.getElementById("rate-panel");
const anglePanel = document.getElementById("angle-panel");

// Decorative starfields use fresh random positions and timing each time the app opens.
function addAmbientStarfield(container, count, brightChance) {
    if (!container || container.querySelector(":scope > .ambient-starfield")) return;

    const starfield = document.createElement("div");
    starfield.className = "ambient-starfield";
    starfield.setAttribute("aria-hidden", "true");

    for (let index = 0; index < count; index += 1) {
        const star = document.createElement("i");
        const bright = Math.random() < brightChance;
        star.className = bright ? "ambient-star is-bright" : "ambient-star";
        star.style.setProperty("--star-x", `${4 + Math.random() * 92}%`);
        star.style.setProperty("--star-y", `${8 + Math.random() * 84}%`);
        star.style.setProperty("--star-size", `${bright ? 2.4 + Math.random() * 2 : 1 + Math.random() * 1.4}px`);
        star.style.setProperty("--star-delay", `${-Math.random() * 7}s`);
        star.style.setProperty("--star-duration", `${bright ? 2.2 + Math.random() * 2.6 : 3.5 + Math.random() * 4}s`);
        star.style.setProperty("--star-peak", `${bright ? .72 + Math.random() * .28 : .34 + Math.random() * .4}`);
        starfield.appendChild(star);
    }

    container.appendChild(starfield);
}

addAmbientStarfield(document.querySelector(".workspace-header"), 28, .42);
addAmbientStarfield(document.querySelector(".main-content .pid-glass-panel"), 20, .14);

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
