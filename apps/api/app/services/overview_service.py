from app.services.config_service import list_experiments, list_scene_configs


def get_overview() -> dict:
    scenes = list_scene_configs()
    experiments = list_experiments()
    return {
        "project": {
            "name": "基于多智能体的校园场景仿真平台",
            "focus": "心理状态演化、事件注入、群体互动与可视化回放",
        },
        "stats": {
            "sceneCount": len(scenes),
            "experimentCount": len(experiments),
            "coreModules": 7,
        },
        "milestones": [
            "完成三类核心场景建模",
            "完成事件驱动心理状态更新",
            "完成网站可视化回放闭环",
        ],
    }
