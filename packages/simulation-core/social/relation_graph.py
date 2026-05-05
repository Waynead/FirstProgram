def build_relation_snapshot(agents) -> list[dict]:
    edges = []
    for agent in agents:
        for target in agent.social_links:
            edges.append(
                {
                    "source": agent.agent_id,
                    "target": target,
                    "weight": max(1, round(agent.mental_state.get("support", 0.5) * 10)),
                }
            )
    return edges
