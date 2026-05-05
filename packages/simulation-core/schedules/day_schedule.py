from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ScheduleBlock:
    block_id: str
    label: str
    start_step: int
    end_step: int
    scene_id: str
    allowed_actions: list[str]
    default_goal: str
    checkpoint_tag: str | None = None


WEEKDAY_DEFAULT: list[ScheduleBlock] = [
    ScheduleBlock(
        block_id="morning_dorm",
        label="07:00-07:45 Morning Dorm",
        start_step=0,
        end_step=2,
        scene_id="dormitory",
        allowed_actions=["rest", "study", "private_chat", "withdraw", "comfort"],
        default_goal="stabilize_before_class",
        checkpoint_tag="morning_baseline",
    ),
    ScheduleBlock(
        block_id="morning_class",
        label="08:00-09:45 Morning Class",
        start_step=3,
        end_step=7,
        scene_id="classroom",
        allowed_actions=["attend_class", "listen", "ask_question", "whisper", "observe", "withdraw"],
        default_goal="follow_class_duty",
    ),
    ScheduleBlock(
        block_id="lunch",
        label="12:00-12:45 Lunch Break",
        start_step=8,
        end_step=10,
        scene_id="cafeteria",
        allowed_actions=["line_up", "eat", "sit_chat", "observe", "leave"],
        default_goal="restore_energy",
        checkpoint_tag="midday_followup",
    ),
    ScheduleBlock(
        block_id="afternoon_class",
        label="14:00-15:45 Afternoon Class",
        start_step=11,
        end_step=14,
        scene_id="classroom",
        allowed_actions=["attend_class", "listen", "ask_question", "whisper", "observe", "withdraw"],
        default_goal="maintain_academic_focus",
    ),
    ScheduleBlock(
        block_id="courtyard_activity",
        label="17:00-17:45 Courtyard Activity",
        start_step=15,
        end_step=17,
        scene_id="courtyard",
        allowed_actions=["walk", "exercise", "sit_alone", "group_talk", "relax"],
        default_goal="release_tension",
    ),
    ScheduleBlock(
        block_id="class_group_evening",
        label="19:00-19:30 Class Group",
        start_step=18,
        end_step=19,
        scene_id="class_group",
        allowed_actions=["read_message", "send_message", "support_reply", "rumor_reply", "lurk"],
        default_goal="process_social_signal",
    ),
    ScheduleBlock(
        block_id="night_dorm",
        label="21:00-22:15 Night Dorm",
        start_step=20,
        end_step=23,
        scene_id="dormitory",
        allowed_actions=["rest", "study", "private_chat", "withdraw", "comfort"],
        default_goal="recover_for_next_day",
        checkpoint_tag="evening_followup",
    ),
]


SCHEDULE_LIBRARY = {
    "weekday_default": WEEKDAY_DEFAULT,
}


def get_schedule(schedule_id: str) -> list[ScheduleBlock]:
    return list(SCHEDULE_LIBRARY.get(schedule_id, WEEKDAY_DEFAULT))


def block_for_step(schedule: list[ScheduleBlock], step: int) -> ScheduleBlock:
    for block in schedule:
        if block.start_step <= step <= block.end_step:
            return block
    return schedule[-1]
