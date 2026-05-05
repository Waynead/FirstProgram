SCENE_THEMES = {
    "classroom": {
        "ground": "#d8c49a",
        "accent": "#5b7c99",
        "decor": "#8b5a2b",
        "label": "教室"
    },
    "dormitory": {
        "ground": "#cab7a2",
        "accent": "#6b8f71",
        "decor": "#7c5235",
        "label": "宿舍"
    },
    "class_group": {
        "ground": "#202938",
        "accent": "#4ea1d3",
        "decor": "#3a4b63",
        "label": "班级群"
    },
    "cafeteria": {
        "ground": "#dbc29a",
        "accent": "#d97706",
        "decor": "#8b5e34",
        "label": "食堂"
    },
    "courtyard": {
        "ground": "#84c16a",
        "accent": "#3b82f6",
        "decor": "#5b7c4f",
        "label": "操场"
    },
}


def build_scene_snapshot(scene: dict) -> dict:
    theme = SCENE_THEMES.get(scene["id"], SCENE_THEMES["classroom"])
    return {
        "id": scene["id"],
        "name": scene["name"],
        "category": scene["category"],
        "grid_width": scene.get("grid_width", 16),
        "grid_height": scene.get("grid_height", 12),
        "palette": theme,
        "zones": scene.get("zones", []),
    }


def build_agent_pose(scene: dict, agent, action: str, slot_index: int, step: int) -> dict:
    scene_id = scene["id"]
    if scene_id == "classroom":
        columns = 4
        col = slot_index % columns
        row = slot_index // columns
        x = 4 + col * 3
        y = 4 + row * 2
        if action == "ask_question":
            x, y = 9, 2 + (slot_index % 2)
        elif action == "withdraw":
            x, y = 16, 9
    elif scene_id == "dormitory":
        x = 3 + (slot_index % 3) * 4
        y = 4 + (slot_index // 3) * 3
        if action == "comfort":
            x, y = 8 + (slot_index % 2), 6
        elif action == "rest":
            y = 3 + (slot_index % 2)
        elif action == "withdraw":
            x, y = 12, 8
    elif scene_id == "cafeteria":
        x = 2 + (slot_index % 4) * 3
        y = 4 + (slot_index // 4) * 2
        if action == "line_up":
            x, y = 12, 3 + slot_index % 4
        elif action == "eat":
            x, y = 6 + (slot_index % 3) * 2, 8
    elif scene_id == "courtyard":
        x = 3 + (slot_index % 4) * 3
        y = 3 + (slot_index // 4) * 2
        if action == "exercise":
            x, y = 9 + (slot_index % 2), 5 + (slot_index % 3)
        elif action == "sit_alone":
            x, y = 15, 8
    else:
        x = 3 + (slot_index % 4) * 3
        y = 4 + (slot_index // 4) * 2
        if action in {"send_message", "support_reply", "rumor_reply"}:
            y = 7 + ((step + slot_index) % 2)
        elif action in {"withdraw", "lurk"}:
            x, y = 14, 9

    return {
        "id": agent.agent_id,
        "name": getattr(agent, "name", agent.agent_id),
        "grade": getattr(agent, "grade", 0),
        "major": getattr(agent, "major", ""),
        "x": x,
        "y": y,
        "action": action,
        "goal": getattr(agent.decision, "goal", ""),
        "mood": int(round((agent.mental_state.get("mood_valence", 0.0) + 1.0) * 50)),
        "stress": int(round(agent.mental_state.get("stress", 0.0) * 100)),
        "support": int(round(agent.mental_state.get("support", 0.0) * 100)),
        "phq9_score": getattr(getattr(agent, "latest_assessment", None), "score", 0),
        "phq9_severity": getattr(getattr(agent, "latest_assessment", None), "severity", "minimal"),
        "color": _agent_color(agent.agent_id),
    }


def _agent_color(agent_id: str) -> str:
    palette = ["#ff8a65", "#ffd54f", "#4db6ac", "#64b5f6", "#ba68c8", "#81c784", "#f06292", "#90a4ae"]
    suffix = int(agent_id.split("-")[-1])
    return palette[(suffix - 1) % len(palette)]
