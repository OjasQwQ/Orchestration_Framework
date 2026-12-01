"""Task routing, specialist execution, verification, and synthesis."""

from __future__ import annotations

import json
import re
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from orchestra.config import Settings
from orchestra.providers import Provider, ProviderResponse, create_provider


@dataclass(frozen=True)
class Agent:
    name: str
    specialty: str
    instructions: str
    keywords: tuple[str, ...]


AGENTS = (
    Agent(
        name="research and data",
        specialty="facts, context, evidence, and risks",
        instructions="Identify relevant facts, assumptions, uncertainties, and risks. "
        "Separate known information from what must be verified.",
        keywords=(
            "research", "data", "evidence", "fact", "source", "risk", "analysis", "analyze",
            "compare", "investigate", "measure", "statistics",
        ),
    ),
    Agent(
        name="strategy and design",
        specialty="workflows, solution structure, and experience",
        instructions="Develop a coherent approach, architecture, or workflow. Explain "
        "important trade-offs and how the proposed solution should fit together.",
        keywords=(
            "strategy", "design", "plan", "workflow", "architecture", "approach",
            "structure", "experience", "roadmap", "organize",
        ),
    ),
    Agent(
        name="execution and action",
        specialty="concrete outputs, implementation steps, and metrics",
        instructions="Turn the task into concrete deliverables and ordered actions. "
        "Include practical acceptance criteria or metrics where useful.",
        keywords=(
            "implement", "build", "create", "execute", "code", "action", "deliver",
            "steps", "launch", "deploy", "automate", "fix",
        ),
    ),
)


@dataclass
class AgentResult:
    agent: str
    task: str
    status: str
    output: str
    review: str
    tool_calls: list[str] = field(default_factory=list)


@dataclass
class RunResult:
    run_id: str
    status: str
    problem: str
    theme: str
    provider: str
    mode: str
    model: str
    plan: dict[str, Any]
    results: list[AgentResult]
    final: str
    duration_seconds: float
    run_dir: Path
    artifacts: list[Path]

    @property
    def tool_calls(self) -> int:
        return sum(len(result.tool_calls) for result in self.results)

    @property
    def trace(self) -> list[dict[str, Any]]:
        return [asdict(result) for result in self.results]

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "status": self.status,
            "problem": self.problem,
            "theme": self.theme,
            "provider": self.provider,
            "mode": self.mode,
            "model": self.model,
            "plan": self.plan,
            "results": self.trace,
            "trace": self.trace,
            "final": self.final,
            "duration_seconds": self.duration_seconds,
            "tool_calls": self.tool_calls,
            "run_dir": str(self.run_dir),
            "artifacts": [str(path) for path in self.artifacts],
        }


def _score(agent: Agent, words: set[str]) -> int:
    return sum(1 for keyword in agent.keywords if keyword in words)


class Orchestra:
    def __init__(
        self,
        settings: Settings,
        *,
        echo: bool = False,
        provider: Provider | None = None,
    ) -> None:
        self.settings = settings
        self.echo = echo
        self.provider = provider or create_provider(
            settings.provider,
            api_key=settings.api_key,
            model=settings.model,
            base_url=settings.base_url,
        )

    def _plan(self, problem: str, theme: str) -> dict[str, Any]:
        words = set(re.findall(r"[a-z0-9]+", f"{problem} {theme}".lower()))
        ranked = sorted(
            ((_score(agent, words), index, agent) for index, agent in enumerate(AGENTS)),
            key=lambda item: (-item[0], item[1]),
        )
        selected = [item[2] for item in ranked if item[0] > 0]
        if not selected:
            selected = list(AGENTS)
        tasks = [
            {
                "agent": agent.name,
                "specialty": agent.specialty,
                "task": f"{agent.instructions}\n\nUser task: {problem}"
                + (f"\nTheme: {theme}" if theme else ""),
            }
            for agent in selected
        ]
        return {
            "goal": problem,
            "theme": theme,
            "routing": [
                {"agent": agent.name, "specialty": agent.specialty}
                for agent in selected
            ],
            "tasks": tasks,
            "verification": [
                "Every selected specialist returns non-empty output.",
                "The final synthesis returns non-empty output.",
            ],
        }

    def run(self, problem: str, *, theme: str = "") -> RunResult:
        problem = problem.strip()
        theme = theme.strip()
        if not problem:
            raise ValueError("problem must not be empty")

        started = datetime.now(timezone.utc)
        run_id = uuid.uuid4().hex
        plan = self._plan(problem, theme)
        results: list[AgentResult] = []

        for task in plan["tasks"]:
            self._log(f"routing to {task['agent']}")
            response = self.provider.complete(
                system_prompt=(
                    f"You are the {task['agent']} specialist in a multi-agent orchestra. "
                    f"Your focus is {task['specialty']}. Provide a concise, useful analysis. "
                    "Do not claim to have verified facts you have not checked."
                ),
                user_prompt=task["task"],
                enable_tools=True,
            )
            results.append(self._verify_agent_output(task, response))

        final_response = self.provider.complete(
            system_prompt=(
                "You are the final synthesis stage of an AI orchestration framework. "
                "Combine the specialist outputs into one clear, actionable response. "
                "Preserve uncertainty and call out conflicting recommendations."
            ),
            user_prompt=json.dumps(
                {
                    "problem": problem,
                    "theme": theme,
                    "specialist_outputs": [
                        {"agent": result.agent, "output": result.output}
                        for result in results
                    ],
                },
                ensure_ascii=False,
                indent=2,
            ),
        )
        final = final_response.text.strip()
        if not final:
            raise ValueError("final synthesis returned empty output")

        duration = (datetime.now(timezone.utc) - started).total_seconds()
        run_dir = Path(self.settings.run_directory) / run_id
        artifacts = self._write_artifacts(
            run_dir,
            run_id=run_id,
            problem=problem,
            theme=theme,
            plan=plan,
            results=results,
            final=final,
            duration=duration,
            provider=self.settings.provider,
            mode="offline-simulated" if self.settings.provider == "mock" else self.settings.provider,
            model=self.settings.model,
        )
        return RunResult(
            run_id=run_id,
            status="complete",
            problem=problem,
            theme=theme,
            provider=self.settings.provider,
            mode="offline-simulated" if self.settings.provider == "mock" else self.settings.provider,
            model=self.settings.model,
            plan=plan,
            results=results,
            final=final,
            duration_seconds=duration,
            run_dir=run_dir,
            artifacts=artifacts,
        )

    @staticmethod
    def _verify_agent_output(task: dict[str, str], response: ProviderResponse) -> AgentResult:
        output = response.text.strip()
        if not output:
            raise ValueError(f"{task['agent']} returned empty output")
        review = "passed: output is non-empty"
        return AgentResult(
            agent=task["agent"],
            task=task["task"],
            status="complete",
            output=output,
            review=review,
            tool_calls=response.tool_calls,
        )

    @staticmethod
    def _write_artifacts(
        run_dir: Path,
        *,
        run_id: str,
        problem: str,
        theme: str,
        plan: dict[str, Any],
        results: list[AgentResult],
        final: str,
        duration: float,
        provider: str,
        mode: str,
        model: str,
    ) -> list[Path]:
        run_dir.mkdir(parents=True, exist_ok=False)
        manifest_path = run_dir / "manifest.json"
        report_path = run_dir / "final.md"
        manifest = {
            "run_id": run_id,
            "status": "complete",
            "provider": provider,
            "mode": mode,
            "model": model,
            "problem": problem,
            "theme": theme,
            "plan": plan,
            "results": [asdict(result) for result in results],
            "final": final,
            "duration_seconds": duration,
        }
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        report = [
            "# Orchestration result",
            "",
            f"**Run:** `{run_id}`  ",
            f"**Theme:** {theme or 'Not specified'}  ",
            f"**Duration:** {duration:.1f}s",
            "",
            "## Problem",
            "",
            problem,
            "",
            "## Final synthesis",
            "",
            final,
            "",
            "## Specialist trace",
        ]
        for result in results:
            report.extend(
                [
                    "",
                    f"### {result.agent}",
                    "",
                    result.output,
                    "",
                    f"Review: {result.review}",
                ]
            )
        report_path.write_text("\n".join(report) + "\n", encoding="utf-8")
        return [manifest_path, report_path]

    def _log(self, message: str) -> None:
        if self.echo:
            print(f"[orchestra] {message}")
