"""Движок демо-сценариев: шаги из content/scenarios/*.json, проход хранится в аккаунте героя, SSE-подписчики.

Проход сценария — часть счёта героя (Account.scenarios) и сохраняется вместе с ним, поэтому переживает
перезапуск бэкенда, а у каждого логина стенда он свой. После прохода всё, что случилось со счётом, остаётся,
а сценарий отмечается пройденным (done: «scenario:<id>»).

«Пройти заново» (reset) перематывает только сценарий: счёт возвращается к снимку, снятому перед прошлым
проходом (деньги, операции, копилка, перехват), а опыт, пройденные истории и уровни остаются.
"""
import asyncio

from app import content
from app.schemas import ChatMessage, DemoState, DemoStep
from app.services import store
from app.services.bank import bank, current_owner
from app.services.risk import live_risk

# Что откатывает «Пройти заново». Опыт, пройденные уровни (done), метрики и другие сценарии не трогаем
_SNAPSHOT_FIELDS = ("persona", "transactions", "outgoing_paused_until", "last_intercept", "goals", "evidence")


def done_key(scenario_id: str) -> str:
    return f"scenario:{scenario_id}"


class DemoEngine:
    def __init__(self) -> None:
        # (владелец, сценарий) → очереди SSE
        self._subscribers: dict[tuple[str, str], set[asyncio.Queue]] = {}
        self._loops: dict[asyncio.Queue, asyncio.AbstractEventLoop] = {}

    def _steps(self, scenario_id: str) -> list[DemoStep]:
        return [DemoStep(**s) for s in content.scenario(scenario_id)["steps"]]

    def _persona_id(self, scenario_id: str) -> str:
        return content.scenario(scenario_id)["persona_id"]

    def _account(self, scenario_id: str):
        return bank.get(self._persona_id(scenario_id))

    def _apply(self, scenario_id: str, index: int) -> None:
        step = self._steps(scenario_id)[index]
        persona_id = self._persona_id(scenario_id)
        for ev in step.bank_events:
            if ev.type == "incoming" and ev.amount:
                bank.incoming(persona_id, ev.amount, ev.counterparty or "Неизвестный", ev.is_new_counterparty)
            elif ev.type == "outgoing" and ev.amount:
                bank.outgoing(
                    persona_id, ev.amount, ev.counterparty or "Неизвестный",
                    channel=ev.channel, category=ev.category or "transfers",
                )

    def _mark_progress(self, scenario_id: str, run: dict) -> None:
        if run["step"] >= len(self._steps(scenario_id)) - 1:
            run["completed"] = True
            self._account(scenario_id).done.add(done_key(scenario_id))

    def _start(self, scenario_id: str) -> dict:
        """Новый проход с шага 0: снимок счёта «до», затем деньги первого шага."""
        account = self._account(scenario_id)
        state = store.to_state(account)
        run = {"step": 0, "completed": False, "before": {k: state[k] for k in _SNAPSHOT_FIELDS}}
        account.scenarios[scenario_id] = run
        self._apply(scenario_id, 0)
        self._mark_progress(scenario_id, run)
        # Проход может начаться с GET (первое открытие сценария) — сохраняем сразу, а не после POST
        bank.save_now(self._persona_id(scenario_id))
        return run

    def _run(self, scenario_id: str) -> dict:
        return self._account(scenario_id).scenarios.get(scenario_id) or self._start(scenario_id)

    def state(self, scenario_id: str) -> DemoState:
        run = self._run(scenario_id)
        steps = self._steps(scenario_id)
        index = min(run["step"], len(steps) - 1)
        account = self._account(scenario_id)
        chat: list[ChatMessage] = [m for s in steps[: index + 1] for m in s.chat]
        return DemoState(
            scenario_id=scenario_id,
            persona=account.persona,
            step_index=index,
            steps_count=len(steps),
            step=steps[index],
            chat_history=chat,
            risk=live_risk(account),
            completed=bool(run.get("completed")),
        )

    def reset(self, scenario_id: str) -> dict:
        """«Пройти заново»: вернуть счёт к снимку перед прошлым проходом и начать сценарий с шага 0."""
        account = self._account(scenario_id)
        previous = account.scenarios.get(scenario_id)
        if previous and previous.get("before"):
            restored = store.from_state({**store.to_state(account), **previous["before"]})
            for name in _SNAPSHOT_FIELDS:
                setattr(account, name, getattr(restored, name))
        account.scenarios.pop(scenario_id, None)
        return self._start(scenario_id)

    def next(self, scenario_id: str) -> None:
        run = self._run(scenario_id)
        if run["step"] < len(self._steps(scenario_id)) - 1:
            run["step"] += 1
            self._apply(scenario_id, run["step"])
            self._mark_progress(scenario_id, run)

    # ---- SSE ----
    def subscribe(self, scenario_id: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue()
        # publish() вызывают синхронные эндпоинты из пула потоков — запоминаем цикл событий подписчика
        self._loops[q] = asyncio.get_running_loop()
        self._subscribers.setdefault((current_owner(), scenario_id), set()).add(q)
        return q

    def unsubscribe(self, scenario_id: str, q: asyncio.Queue) -> None:
        self._subscribers.get((current_owner(), scenario_id), set()).discard(q)
        self._loops.pop(q, None)

    def publish(self, scenario_id: str) -> None:
        queues = list(self._subscribers.get((current_owner(), scenario_id), set()))
        if not queues:
            return
        payload = self.state(scenario_id).model_dump_json()
        for q in queues:
            loop = self._loops.get(q)
            if loop and not loop.is_closed():
                # asyncio.Queue не потокобезопасна: кладём через цикл событий, иначе подписчик не проснётся
                loop.call_soon_threadsafe(q.put_nowait, payload)

    def publish_for_persona(self, persona_id: str) -> None:
        owner = current_owner()
        for o, scenario_id in list(self._subscribers):
            if o == owner and self._persona_id(scenario_id) == persona_id:
                self.publish(scenario_id)


engine = DemoEngine()
