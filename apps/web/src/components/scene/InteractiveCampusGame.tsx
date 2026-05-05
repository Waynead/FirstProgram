import {
  Button,
  Card,
  Descriptions,
  Drawer,
  Input,
  List,
  Progress,
  Segmented,
  Space,
  Statistic,
  Table,
  Tag,
  Typography,
  message,
} from "antd";
import type { ColumnsType } from "antd/es/table";
import { useEffect, useMemo, useRef, useState } from "react";
import { requestDialogueReply } from "../../api/platform";

type SceneId = "classroom" | "cafeteria" | "courtyard" | "dormitory" | "class_group";
type ActionName =
  | "attend_class"
  | "listen"
  | "ask_question"
  | "whisper"
  | "observe"
  | "withdraw"
  | "rest"
  | "private_chat"
  | "conflict"
  | "comfort"
  | "study"
  | "line_up"
  | "eat"
  | "sit_chat"
  | "leave"
  | "walk"
  | "exercise"
  | "sit_alone"
  | "group_talk"
  | "relax"
  | "read_message"
  | "send_message"
  | "support_reply"
  | "rumor_reply"
  | "lurk";
type EventName = "exam_failure" | "friend_comfort" | "dorm_conflict" | "rumor_spread" | "counselor_talk";
type Mode = "observer" | "takeover";

type Personality = {
  openness: number;
  conscientiousness: number;
  extraversion: number;
  agreeableness: number;
  neuroticism: number;
};

type Psychology = {
  mood_valence: number;
  stress: number;
  self_esteem: number;
  support: number;
  energy: number;
  anxiety: number;
  loneliness: number;
};

type Phq9Assessment = {
  checkpoint: string;
  score: number;
  severity: string;
  answers: Record<string, "A" | "B" | "C" | "D">;
};

type Actor = {
  id: string;
  name: string;
  grade: number;
  major: string;
  background_life_events: string[];
  personality: Personality;
  psychology: Psychology;
  latestAssessment: Phq9Assessment;
  memory: string[];
  recentEvents: string[];
  sceneId: SceneId;
  x: number;
  y: number;
  color: string;
  goal: string;
  action: ActionName;
  bubble?: string;
  controlled?: boolean;
};

type SceneLayout = {
  title: string;
  description: string;
  exits: Array<{ x: number; y: number; nextScene: SceneId; label: string }>;
  spawnPoints: Record<string, { x: number; y: number }>;
};

type ScheduleBlock = {
  id: string;
  label: string;
  timeLabel: string;
  sceneId: SceneId;
  goal: string;
  expectedActions: ActionName[];
};

type InteractionLog = {
  id: string;
  timeLabel: string;
  source: string;
  target: string;
  mode: string;
  action: ActionName;
  content: string;
  impact: { mood: number; stress: number; support: number };
};

type EventLog = {
  id: string;
  timeLabel: string;
  event: EventName;
  sceneId: SceneId;
  description: string;
};

const TILE = 48;
const WIDTH = 8;
const HEIGHT = 6;

const SCENE_ACTIONS: Record<SceneId, ActionName[]> = {
  classroom: ["attend_class", "listen", "ask_question", "whisper", "observe", "withdraw"],
  dormitory: ["rest", "private_chat", "withdraw", "conflict", "comfort", "study"],
  cafeteria: ["line_up", "eat", "sit_chat", "observe", "leave"],
  courtyard: ["walk", "exercise", "sit_alone", "group_talk", "relax"],
  class_group: ["read_message", "send_message", "support_reply", "rumor_reply", "lurk"],
};

const SCENE_LAYOUTS: Record<SceneId, SceneLayout> = {
  classroom: {
    title: "教室",
    description: "课堂时间强调到课、听课和轻度互动。",
    exits: [{ x: 7, y: 2, nextScene: "cafeteria", label: "去食堂" }],
    spawnPoints: {
      "student-01": { x: 2, y: 1 },
      "student-02": { x: 4, y: 1 },
      "student-03": { x: 2, y: 3 },
      "student-04": { x: 5, y: 3 },
      "student-05": { x: 3, y: 4 },
      "student-06": { x: 6, y: 2 },
    },
  },
  cafeteria: {
    title: "食堂",
    description: "用餐时段以排队、吃饭和短时社交为主。",
    exits: [{ x: 0, y: 4, nextScene: "courtyard", label: "去操场" }],
    spawnPoints: {
      "student-01": { x: 2, y: 1 },
      "student-02": { x: 4, y: 1 },
      "student-03": { x: 5, y: 3 },
      "student-04": { x: 2, y: 4 },
      "student-05": { x: 6, y: 2 },
      "student-06": { x: 3, y: 3 },
    },
  },
  courtyard: {
    title: "操场",
    description: "课间和傍晚时段更容易出现散步、独处与群体交流。",
    exits: [{ x: 7, y: 4, nextScene: "dormitory", label: "回宿舍" }],
    spawnPoints: {
      "student-01": { x: 1, y: 1 },
      "student-02": { x: 5, y: 1 },
      "student-03": { x: 3, y: 2 },
      "student-04": { x: 6, y: 4 },
      "student-05": { x: 2, y: 4 },
      "student-06": { x: 4, y: 4 },
    },
  },
  dormitory: {
    title: "宿舍",
    description: "夜间更适合休息、私聊、冲突和支持性陪伴。",
    exits: [{ x: 0, y: 1, nextScene: "class_group", label: "进班群" }],
    spawnPoints: {
      "student-01": { x: 2, y: 1 },
      "student-02": { x: 5, y: 1 },
      "student-03": { x: 2, y: 3 },
      "student-04": { x: 5, y: 3 },
      "student-05": { x: 3, y: 4 },
      "student-06": { x: 6, y: 4 },
    },
  },
  class_group: {
    title: "班级群",
    description: "数字场景中消息扩散、群体支持和谣言传播更明显。",
    exits: [{ x: 7, y: 0, nextScene: "classroom", label: "回教室" }],
    spawnPoints: {
      "student-01": { x: 1, y: 1 },
      "student-02": { x: 3, y: 1 },
      "student-03": { x: 5, y: 1 },
      "student-04": { x: 1, y: 4 },
      "student-05": { x: 3, y: 4 },
      "student-06": { x: 5, y: 4 },
    },
  },
};

const SCHEDULE: ScheduleBlock[] = [
  { id: "morning_dorm", label: "晨间宿舍", timeLabel: "07:00", sceneId: "dormitory", goal: "stabilize_before_day", expectedActions: ["rest", "study", "private_chat"] },
  { id: "morning_class", label: "上午课程", timeLabel: "08:30", sceneId: "classroom", goal: "attend_morning_class", expectedActions: ["attend_class", "listen", "ask_question"] },
  { id: "lunch", label: "午餐时段", timeLabel: "12:00", sceneId: "cafeteria", goal: "recover_energy", expectedActions: ["line_up", "eat", "sit_chat"] },
  { id: "afternoon_class", label: "下午课程", timeLabel: "14:30", sceneId: "classroom", goal: "finish_afternoon_class", expectedActions: ["attend_class", "listen", "withdraw"] },
  { id: "courtyard", label: "傍晚活动", timeLabel: "17:30", sceneId: "courtyard", goal: "release_tension", expectedActions: ["walk", "exercise", "group_talk", "sit_alone"] },
  { id: "class_group", label: "班群活跃", timeLabel: "20:00", sceneId: "class_group", goal: "process_group_information", expectedActions: ["read_message", "send_message", "support_reply", "lurk"] },
  { id: "night_dorm", label: "夜间宿舍", timeLabel: "22:00", sceneId: "dormitory", goal: "prepare_for_sleep", expectedActions: ["rest", "private_chat", "comfort", "study"] },
];

const EVENT_DESCRIPTIONS: Record<EventName, string> = {
  exam_failure: "考试成绩公布带来挫败感与压力。",
  friend_comfort: "来自同伴的安慰与支持。",
  dorm_conflict: "宿舍冲突提升紧张和回避倾向。",
  rumor_spread: "班级中出现谣言扩散与不确定信息。",
  counselor_talk: "辅导员约谈带来外部支持与引导。",
};

const EVENT_IMPACTS: Record<EventName, Partial<Psychology>> = {
  exam_failure: { mood_valence: -0.16, stress: 0.18, self_esteem: -0.1, anxiety: 0.12, energy: -0.06 },
  friend_comfort: { mood_valence: 0.12, stress: -0.1, self_esteem: 0.08, support: 0.14, loneliness: -0.12 },
  dorm_conflict: { mood_valence: -0.14, stress: 0.14, self_esteem: -0.08, support: -0.08, loneliness: 0.1 },
  rumor_spread: { mood_valence: -0.12, stress: 0.12, support: -0.06, anxiety: 0.1, loneliness: 0.08 },
  counselor_talk: { mood_valence: 0.08, stress: -0.12, self_esteem: 0.08, support: 0.1, loneliness: -0.08 },
};

const PHQ9_LABELS = [
  "interest_loss",
  "depressed_mood",
  "sleep_problem",
  "fatigue",
  "appetite_change",
  "low_self_worth",
  "concentration_issue",
  "psychomotor_change",
  "self_harm_risk",
] as const;

const ACTOR_COLORS = ["#ff8a65", "#4db6ac", "#5c6bc0", "#ba68c8", "#f6bd60", "#90be6d"];

export function InteractiveCampusGame() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [actors, setActors] = useState<Actor[]>(() => buildInitialActors());
  const [clockIndex, setClockIndex] = useState(0);
  const [mode, setMode] = useState<Mode>("observer");
  const [controlledActorId, setControlledActorId] = useState<string | null>(null);
  const [selectedActorId, setSelectedActorId] = useState<string | null>(null);
  const [dialogInput, setDialogInput] = useState("");
  const [eventLogs, setEventLogs] = useState<EventLog[]>([]);
  const [interactionLogs, setInteractionLogs] = useState<InteractionLog[]>([]);
  const [currentEvent, setCurrentEvent] = useState<EventName | null>(null);
  const [isRunning, setIsRunning] = useState(false);
  const [sending, setSending] = useState(false);
  const currentBlock = SCHEDULE[clockIndex];
  const currentScene = currentBlock.sceneId;

  const selectedActor = useMemo(
    () => actors.find((actor) => actor.id === selectedActorId) ?? null,
    [actors, selectedActorId]
  );

  const controlledActor = useMemo(
    () => actors.find((actor) => actor.id === controlledActorId) ?? null,
    [actors, controlledActorId]
  );

  const visibleActors = useMemo(
    () => actors.filter((actor) => actor.sceneId === currentScene),
    [actors, currentScene]
  );

  const sceneSummary = useMemo(() => {
    const sceneActors = visibleActors.length;
    const highRisk = visibleActors.filter((actor) => actor.latestAssessment.score >= 10).length;
    return { sceneActors, highRisk };
  }, [visibleActors]);

  useEffect(() => {
    if (!isRunning) return undefined;
    const timer = window.setInterval(() => {
      stepSandbox();
    }, 3500);
    return () => window.clearInterval(timer);
  }, [isRunning, clockIndex, actors, currentEvent]);

  useEffect(() => {
    const handleKey = (event: KeyboardEvent) => {
      if (mode !== "takeover" || !controlledActor || controlledActor.sceneId !== currentScene || isTypingTarget(event.target)) {
        return;
      }
      const delta =
        event.key === "w" || event.key === "ArrowUp" ? { x: 0, y: -1 } :
        event.key === "s" || event.key === "ArrowDown" ? { x: 0, y: 1 } :
        event.key === "a" || event.key === "ArrowLeft" ? { x: -1, y: 0 } :
        event.key === "d" || event.key === "ArrowRight" ? { x: 1, y: 0 } :
        null;
      if (delta) {
        event.preventDefault();
        moveControlledActor(delta.x, delta.y);
        return;
      }
      if (event.key === "e" || event.key === "E") {
        event.preventDefault();
        useNearestExit();
        return;
      }
      if (event.key === " ") {
        event.preventDefault();
        void performQuickDialogue();
      }
    };
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [mode, controlledActor, currentScene, actors, dialogInput, selectedActorId]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const context = canvas.getContext("2d");
    if (!context) return;
    const dpr = window.devicePixelRatio || 1;
    canvas.width = WIDTH * TILE * dpr;
    canvas.height = HEIGHT * TILE * dpr;
    context.setTransform(dpr, 0, 0, dpr, 0, 0);
    context.clearRect(0, 0, WIDTH * TILE, HEIGHT * TILE);
    context.imageSmoothingEnabled = true;

    drawScene(context, currentScene);
    visibleActors.forEach((actor) => drawActor(context, actor, actor.id === selectedActorId, actor.id === controlledActorId));
  }, [visibleActors, selectedActorId, controlledActorId, currentScene]);

  function stepSandbox() {
    const nextIndex = (clockIndex + 1) % SCHEDULE.length;
    const nextBlock = SCHEDULE[nextIndex];
    setClockIndex(nextIndex);
    setCurrentEvent(null);
    setActors((currentActors) =>
      currentActors.map((actor, index) => {
        const expected = nextBlock.expectedActions;
        const nextScene = nextBlock.sceneId;
        const nextAction = chooseAction(actor, nextBlock, currentEvent);
        const nextPsychology = recoverPsychology(actor.psychology, nextAction);
        const assessment = assessPhq9(nextPsychology, actor.personality, actor.recentEvents, actor.background_life_events, nextBlock.label);
        const spawn = SCENE_LAYOUTS[nextScene].spawnPoints[actor.id] ?? { x: 1 + (index % 4), y: 1 + Math.floor(index / 4) };
        return {
          ...actor,
          sceneId: nextScene,
          x: spawn.x,
          y: spawn.y,
          action: nextAction,
          goal: nextBlock.goal,
          bubble: expected.includes(nextAction) ? undefined : actor.bubble,
          psychology: nextPsychology,
          latestAssessment: assessment,
          recentEvents: currentEvent ? [...actor.recentEvents.slice(-3), currentEvent] : actor.recentEvents.slice(-3),
        };
      })
    );
    setInteractionLogs((current) => buildAutonomousInteractions(actors, nextBlock, currentEvent).concat(current).slice(0, 14));
  }

  function moveControlledActor(dx: number, dy: number) {
    if (!controlledActorId) return;
    setActors((currentActors) =>
      currentActors.map((actor) => {
        if (actor.id !== controlledActorId || actor.sceneId !== currentScene) return actor;
        return {
          ...actor,
          x: clampGrid(actor.x + dx, WIDTH),
          y: clampGrid(actor.y + dy, HEIGHT),
        };
      })
    );
  }

  function useNearestExit() {
    if (!controlledActor) return;
    const exit = SCENE_LAYOUTS[currentScene].exits.find((item) => distance(item, controlledActor) <= 1.5);
    if (!exit) {
      message.info("当前角色离出口还不够近。", 1.2);
      return;
    }
    setActors((currentActors) =>
      currentActors.map((actor) => {
        if (actor.id !== controlledActor.id) return actor;
        const spawn = SCENE_LAYOUTS[exit.nextScene].spawnPoints[actor.id] ?? { x: 1, y: 1 };
        return {
          ...actor,
          sceneId: exit.nextScene,
          x: spawn.x,
          y: spawn.y,
          action: "observe",
          goal: `switch_to_${exit.nextScene}`,
          bubble: `${SCENE_LAYOUTS[exit.nextScene].title}中`,
        };
      })
    );
    message.success(`已切换到${SCENE_LAYOUTS[exit.nextScene].title}。`, 1.2);
  }

  function selectActor(actorId: string) {
    setSelectedActorId(actorId);
  }

  function takeControl() {
    if (!selectedActor) return;
    setMode("takeover");
    setControlledActorId(selectedActor.id);
    message.success(`已接管 ${selectedActor.name}。`, 1.2);
  }

  function releaseControl() {
    setMode("observer");
    setControlledActorId(null);
    message.info("已切回旁观模式。", 1.2);
  }

  function injectEvent(eventName: EventName) {
    const description = EVENT_DESCRIPTIONS[eventName];
    const timeLabel = currentBlock.timeLabel;
    setCurrentEvent(eventName);
    setEventLogs((current) => [
      { id: `${Date.now()}-${eventName}`, timeLabel, event: eventName, sceneId: currentScene, description },
      ...current,
    ].slice(0, 10));
    setActors((currentActors) =>
      currentActors.map((actor) => {
        if (actor.sceneId !== currentScene) return actor;
        const nextPsychology = applyPsychologyImpact(actor.psychology, EVENT_IMPACTS[eventName], actor.personality);
        return {
          ...actor,
          psychology: nextPsychology,
          latestAssessment: assessPhq9(nextPsychology, actor.personality, [...actor.recentEvents, eventName], actor.background_life_events, `${currentBlock.label}-事件后`),
          recentEvents: [...actor.recentEvents.slice(-3), eventName],
          bubble: eventBubble(eventName),
        };
      })
    );
  }

  async function performQuickDialogue() {
    if (!controlledActor) {
      message.info("请先接管一个角色。", 1.2);
      return;
    }
    const target = selectedActor && selectedActor.id !== controlledActor.id ? selectedActor : nearestPeer(controlledActor, visibleActors);
    if (!target) {
      message.info("当前场景没有合适的交流对象。", 1.2);
      return;
    }
    const text = dialogInput.trim() || "我想和你聊聊最近的状态。";
    const actionName = resolveDialogueAction(currentScene);
    await sendDialogue(controlledActor, target, text, actionName);
  }

  async function sendDialogue(source: Actor, target: Actor, text: string, actionName: ActionName) {
    const modeHint = inferDialogueMode(source, target, actionName, currentEvent);
    setSending(true);
    let reply = `${target.name}在认真听。`;
    try {
      const result = await requestDialogueReply({
        scene_id: currentScene,
        source_id: source.id,
        target_id: target.id,
        mode: modeHint,
        event: currentEvent,
        user_message: text,
        source_state: source.psychology,
        target_state: target.psychology,
        memory: [...source.memory.slice(-3), ...target.memory.slice(-4)],
      });
      reply = result.reply;
      if (result.used_fallback) {
        message.info("当前使用本地回退回复。", 1);
      }
    } catch {
      message.warning("对话接口暂时不可用，已使用回退回复。", 1.4);
    } finally {
      setSending(false);
    }

    const sourceDelta = modeHint === "support" ? { mood: 0.04, stress: -0.05, support: 0.06 } : { mood: -0.02, stress: 0.04, support: 0 };
    const targetDelta = modeHint === "support" ? { mood: 0.06, stress: -0.06, support: 0.08 } : { mood: -0.04, stress: 0.05, support: -0.02 };

    setActors((currentActors) =>
      currentActors.map((actor) => {
        if (actor.id === source.id) {
          const psychology = mutatePsychology(actor.psychology, sourceDelta);
          return {
            ...actor,
            action: actionName,
            goal: currentBlock.goal,
            bubble: text.slice(0, 20),
            psychology,
            latestAssessment: assessPhq9(psychology, actor.personality, actor.recentEvents, actor.background_life_events, `${currentBlock.label}-互动后`),
            memory: appendMemory(actor.memory, `对${target.name}说：${text}`),
          };
        }
        if (actor.id === target.id) {
          const psychology = mutatePsychology(actor.psychology, targetDelta);
          return {
            ...actor,
            bubble: reply,
            psychology,
            latestAssessment: assessPhq9(psychology, actor.personality, actor.recentEvents, actor.background_life_events, `${currentBlock.label}-互动后`),
            memory: appendMemory(actor.memory, `${source.name}：${text}`),
          };
        }
        return actor;
      })
    );

    setInteractionLogs((current) => [
      {
        id: `${Date.now()}-${source.id}-${target.id}`,
        timeLabel: currentBlock.timeLabel,
        source: source.id,
        target: target.id,
        mode: modeHint,
        action: actionName,
        content: `${source.name}：${text} / ${target.name}：${reply}`,
        impact: {
          mood: Math.round(targetDelta.mood * 100),
          stress: Math.round(targetDelta.stress * 100),
          support: Math.round(targetDelta.support * 100),
        },
      },
      ...current,
    ].slice(0, 14));
    setDialogInput("");
  }

  function onCanvasClick(event: React.MouseEvent<HTMLCanvasElement>) {
    const rect = event.currentTarget.getBoundingClientRect();
    const x = Math.floor((event.clientX - rect.left) / (rect.width / WIDTH));
    const y = Math.floor((event.clientY - rect.top) / (rect.height / HEIGHT));
    const actor = visibleActors.find((item) => item.x === x && item.y === y);
    if (actor) {
      selectActor(actor.id);
      return;
    }
    const exit = SCENE_LAYOUTS[currentScene].exits.find((item) => item.x === x && item.y === y);
    if (exit && controlledActor) {
      useNearestExit();
    }
  }

  const eventColumns: ColumnsType<EventLog> = [
    { title: "时间", dataIndex: "timeLabel", key: "timeLabel", width: 82 },
    { title: "事件", dataIndex: "event", key: "event", render: (value: EventName) => <Tag color="magenta">{value}</Tag> },
    { title: "说明", dataIndex: "description", key: "description" },
  ];

  return (
    <div className="game-layout game-layout-wide">
      <div className="game-panel game-panel-wide">
        <Card size="small" title="实时沙盘控制">
          <Space direction="vertical" size="small" style={{ width: "100%" }}>
            <Space wrap>
              <Tag color="blue">{currentBlock.timeLabel}</Tag>
              <Tag color="purple">{SCENE_LAYOUTS[currentScene].title}</Tag>
              <Tag color={mode === "observer" ? "default" : "gold"}>{mode === "observer" ? "旁观模式" : "接管模式"}</Tag>
              {currentEvent ? <Tag color="red">{currentEvent}</Tag> : <Tag>无突发事件</Tag>}
            </Space>
            <Typography.Text>{SCENE_LAYOUTS[currentScene].description}</Typography.Text>
            <Space wrap>
              <Button type={isRunning ? "default" : "primary"} onClick={() => setIsRunning((value) => !value)}>
                {isRunning ? "暂停推进" : "自动推进"}
              </Button>
              <Button onClick={() => stepSandbox()}>单步推进</Button>
              {mode === "takeover" ? <Button onClick={releaseControl}>释放控制</Button> : null}
            </Space>
          </Space>
        </Card>

        <Card size="small" title="场景观察">
          <Space size="large">
            <Statistic title="当前场景角色" value={sceneSummary.sceneActors} />
            <Statistic title="高风险个体" value={sceneSummary.highRisk} />
            <Statistic title="互动日志" value={interactionLogs.length} />
          </Space>
        </Card>

        <div className="pixel-stage game-stage">
          <canvas ref={canvasRef} className="pixel-canvas game-canvas" onClick={onCanvasClick} />
        </div>

        <Card size="small" title="叙事框">
          <Typography.Text strong>{currentBlock.label}</Typography.Text>
          <Typography.Paragraph style={{ marginBottom: 8 }}>
            当前目标：{currentBlock.goal}。建议行为：{currentBlock.expectedActions.join(" / ")}
          </Typography.Paragraph>
          <Space.Compact style={{ width: "100%" }}>
            <Input
              value={dialogInput}
              onChange={(event) => setDialogInput(event.target.value)}
              onPressEnter={() => void performQuickDialogue()}
              placeholder="输入一句话，对当前选中角色或最近角色发起互动"
            />
            <Button type="primary" loading={sending} onClick={() => void performQuickDialogue()}>
              发送
            </Button>
          </Space.Compact>
        </Card>
      </div>

      <div className="game-panel game-panel-wide">
        <Card size="small" title="事件注入">
          <Space wrap>
            <Button size="small" onClick={() => injectEvent("exam_failure")}>考试失利</Button>
            <Button size="small" onClick={() => injectEvent("friend_comfort")}>朋友安慰</Button>
            <Button size="small" onClick={() => injectEvent("dorm_conflict")}>宿舍冲突</Button>
            <Button size="small" onClick={() => injectEvent("rumor_spread")}>谣言传播</Button>
            <Button size="small" onClick={() => injectEvent("counselor_talk")}>辅导员谈话</Button>
          </Space>
        </Card>

        <Card size="small" title="日程块">
          <Segmented
            block
            value={currentBlock.id}
            options={SCHEDULE.map((block) => ({ label: block.label, value: block.id }))}
            onChange={(value) => {
              const nextIndex = SCHEDULE.findIndex((item) => item.id === value);
              if (nextIndex >= 0) {
                setClockIndex(nextIndex);
                setCurrentEvent(null);
              }
            }}
          />
        </Card>

        <Card size="small" title="角色列表">
          <List
            size="small"
            dataSource={visibleActors}
            renderItem={(actor) => (
              <List.Item
                actions={[
                  <Button key="view" type="link" onClick={() => selectActor(actor.id)}>查看</Button>,
                  mode === "observer" ? <Button key="take" type="link" onClick={() => { setSelectedActorId(actor.id); setTimeout(() => takeControl(), 0); }}>接管</Button> : null,
                ].filter(Boolean)}
              >
                <List.Item.Meta
                  title={
                    <Space>
                      <span>{actor.name}</span>
                      {controlledActorId === actor.id ? <Tag color="gold">操控中</Tag> : null}
                    </Space>
                  }
                  description={`当前动作：${actor.action} ｜ PHQ-9：${actor.latestAssessment.score} (${actor.latestAssessment.severity})`}
                />
              </List.Item>
            )}
          />
        </Card>

        <Card size="small" title="突发事件记录">
          <Table<EventLog> size="small" rowKey="id" pagination={false} columns={eventColumns} dataSource={eventLogs} />
        </Card>

        <Card size="small" title="群体交互链">
          <List
            size="small"
            dataSource={interactionLogs}
            renderItem={(item) => (
              <List.Item>
                <List.Item.Meta
                  title={`${item.timeLabel} ｜ ${item.source} -> ${item.target} ｜ ${item.mode}`}
                  description={`${item.content} ｜ mood ${formatSigned(item.impact.mood)} / stress ${formatSigned(item.impact.stress)} / support ${formatSigned(item.impact.support)}`}
                />
              </List.Item>
            )}
          />
        </Card>
      </div>

      <Drawer
        open={Boolean(selectedActor)}
        onClose={() => setSelectedActorId(null)}
        title={selectedActor ? `${selectedActor.name} 角色面板` : "角色面板"}
        placement="right"
        width={430}
      >
        {selectedActor ? (
          <Space direction="vertical" size="middle" style={{ width: "100%" }}>
            <Descriptions size="small" column={1} bordered>
              <Descriptions.Item label="姓名">{selectedActor.name}</Descriptions.Item>
              <Descriptions.Item label="年级">{selectedActor.grade}</Descriptions.Item>
              <Descriptions.Item label="专业">{selectedActor.major}</Descriptions.Item>
              <Descriptions.Item label="背景事件">{selectedActor.background_life_events.join(" / ") || "无"}</Descriptions.Item>
              <Descriptions.Item label="当前场景">{SCENE_LAYOUTS[selectedActor.sceneId].title}</Descriptions.Item>
              <Descriptions.Item label="短期目标">{selectedActor.goal}</Descriptions.Item>
              <Descriptions.Item label="当前行为">{selectedActor.action}</Descriptions.Item>
            </Descriptions>

            <Card size="small" title="大五人格">
              <Typography.Paragraph>O {selectedActor.personality.openness.toFixed(2)} ｜ C {selectedActor.personality.conscientiousness.toFixed(2)} ｜ E {selectedActor.personality.extraversion.toFixed(2)}</Typography.Paragraph>
              <Typography.Paragraph>A {selectedActor.personality.agreeableness.toFixed(2)} ｜ N {selectedActor.personality.neuroticism.toFixed(2)}</Typography.Paragraph>
            </Card>

            <Card size="small" title="心理状态">
              {renderPsychology(selectedActor.psychology)}
            </Card>

            <Card size="small" title="最新 PHQ-9">
              <Typography.Text strong>{`总分 ${selectedActor.latestAssessment.score} ｜ ${selectedActor.latestAssessment.severity}`}</Typography.Text>
              <List
                size="small"
                dataSource={Object.entries(selectedActor.latestAssessment.answers)}
                renderItem={([question, answer]) => <List.Item>{`${question}: ${answer}`}</List.Item>}
              />
            </Card>

            <Card size="small" title="近期记忆">
              <List size="small" dataSource={selectedActor.memory.slice(-8).reverse()} renderItem={(item) => <List.Item>{item}</List.Item>} />
            </Card>

            <Card size="small" title="快速操作">
              <Space wrap>
                {mode === "observer" ? <Button onClick={takeControl}>接管该角色</Button> : null}
                <Button onClick={() => setDialogInput("我最近一直有点绷着，想和你聊聊。")}>预填焦虑对话</Button>
                <Button onClick={() => setDialogInput("谢谢你刚刚愿意听我说。")}>预填感谢对话</Button>
              </Space>
            </Card>
          </Space>
        ) : null}
      </Drawer>
    </div>
  );
}

function buildInitialActors(): Actor[] {
  const baseData = [
    { id: "student-01", name: "林川", grade: 2, major: "软件工程", backgrounds: ["academic_pressure_history"] },
    { id: "student-02", name: "陈岚", grade: 1, major: "心理学", backgrounds: [] },
    { id: "student-03", name: "于泽", grade: 3, major: "计算机科学", backgrounds: ["family_change"] },
    { id: "student-04", name: "赵宁", grade: 2, major: "数据科学", backgrounds: ["long_term_interpersonal_conflict"] },
    { id: "student-05", name: "孙晴", grade: 4, major: "教育学", backgrounds: [] },
    { id: "student-06", name: "许墨", grade: 1, major: "人工智能", backgrounds: ["academic_pressure_history"] },
  ];
  return baseData.map((item, index) => {
    const personality = {
      openness: clamp01(0.45 + ((index * 17) % 20) / 100),
      conscientiousness: clamp01(0.42 + ((index * 13 + 7) % 26) / 100),
      extraversion: clamp01(0.36 + ((index * 19 + 4) % 30) / 100),
      agreeableness: clamp01(0.41 + ((index * 11 + 5) % 28) / 100),
      neuroticism: clamp01(0.3 + ((index * 23 + 9) % 34) / 100),
    };
    const psychology: Psychology = {
      mood_valence: clampSigned(0.18 - personality.neuroticism * 0.36),
      stress: clamp01(0.22 + personality.neuroticism * 0.28 + item.backgrounds.length * 0.08),
      self_esteem: clamp01(0.56 + personality.conscientiousness * 0.12 - personality.neuroticism * 0.18),
      support: clamp01(0.42 + personality.extraversion * 0.15 + personality.agreeableness * 0.1),
      energy: clamp01(0.56 + personality.conscientiousness * 0.08 - personality.neuroticism * 0.06),
      anxiety: clamp01(0.2 + personality.neuroticism * 0.32),
      loneliness: clamp01(0.26 + (1 - personality.extraversion) * 0.22 - personality.agreeableness * 0.08),
    };
    const assessment = assessPhq9(psychology, personality, [], item.backgrounds, "晨间基线");
    const spawn = SCENE_LAYOUTS.dormitory.spawnPoints[item.id];
    return {
      id: item.id,
      name: item.name,
      grade: item.grade,
      major: item.major,
      background_life_events: item.backgrounds,
      personality,
      psychology,
      latestAssessment: assessment,
      memory: [],
      recentEvents: [],
      sceneId: "dormitory",
      x: spawn.x,
      y: spawn.y,
      color: ACTOR_COLORS[index % ACTOR_COLORS.length],
      goal: "stabilize_before_day",
      action: "rest",
    };
  });
}

function chooseAction(actor: Actor, block: ScheduleBlock, currentEvent: EventName | null): ActionName {
  const allowed = SCENE_ACTIONS[block.sceneId];
  const scores = new Map<ActionName, number>();
  for (const action of allowed) {
    let score = 0.2;
    if (block.expectedActions.includes(action)) score += 1;
    if (["attend_class", "listen", "study", "line_up", "eat"].includes(action)) score += actor.personality.conscientiousness * 0.7;
    if (["group_talk", "sit_chat", "send_message", "ask_question"].includes(action)) score += actor.personality.extraversion * 0.7 + actor.psychology.support * 0.2;
    if (["comfort", "support_reply"].includes(action)) score += actor.personality.agreeableness * 0.8 + actor.psychology.support * 0.25;
    if (["withdraw", "sit_alone", "lurk"].includes(action)) score += actor.personality.neuroticism * 0.75 + actor.psychology.stress * 0.8 + actor.psychology.loneliness * 0.4;
    if (["rest", "relax"].includes(action)) score += (1 - actor.psychology.energy) * 0.8 + actor.psychology.stress * 0.3;
    if (action === "rumor_reply" && currentEvent === "rumor_spread") score += 0.6;
    if (action === "comfort" && currentEvent === "friend_comfort") score += 0.3;
    if (action === "conflict" && currentEvent === "dorm_conflict") score += 0.5;
    if (action === "ask_question" && actor.psychology.self_esteem < 0.35) score -= 0.5;
    scores.set(action, Math.max(0.01, score));
  }
  return Array.from(scores.entries()).sort((a, b) => b[1] - a[1])[0][0];
}

function recoverPsychology(psychology: Psychology, action: ActionName): Psychology {
  const next = { ...psychology };
  if (["rest", "relax", "eat"].includes(action)) next.energy = clamp01(next.energy + 0.06);
  if (["comfort", "support_reply", "group_talk", "sit_chat"].includes(action)) next.support = clamp01(next.support + 0.04);
  if (["withdraw", "sit_alone"].includes(action)) next.loneliness = clamp01(next.loneliness + 0.04);
  next.stress = clamp01(next.stress - 0.02);
  next.mood_valence = clampSigned(next.mood_valence + 0.02);
  return next;
}

function buildAutonomousInteractions(actors: Actor[], block: ScheduleBlock, currentEvent: EventName | null): InteractionLog[] {
  const sceneActors = actors.filter((actor) => actor.sceneId === block.sceneId);
  const logs: InteractionLog[] = [];
  for (let index = 0; index < sceneActors.length - 1; index += 1) {
    const source = sceneActors[index];
    const target = sceneActors[index + 1];
    const mode = inferDialogueMode(source, target, source.action, currentEvent);
    const content =
      mode === "support"
        ? `${source.name}更倾向于用支持性语言回应${target.name}。`
        : mode === "pressure"
          ? `${source.name}在高压状态下把紧张感传给了${target.name}。`
          : mode === "rumor"
            ? `${source.name}在群体里放大了不确定信息。`
            : `${source.name}和${target.name}进行了低强度同步交流。`;
    logs.push({
      id: `${block.id}-${source.id}-${target.id}`,
      timeLabel: block.timeLabel,
      source: source.id,
      target: target.id,
      mode,
      action: source.action,
      content,
      impact: {
        mood: mode === "support" ? 4 : mode === "pressure" ? -4 : mode === "rumor" ? -3 : 1,
        stress: mode === "support" ? -4 : mode === "pressure" ? 6 : mode === "rumor" ? 4 : 0,
        support: mode === "support" ? 7 : mode === "rumor" ? -3 : 1,
      },
    });
  }
  return logs;
}

function assessPhq9(
  psychology: Psychology,
  personality: Personality,
  recentEvents: string[],
  backgroundLifeEvents: string[],
  checkpoint: string
): Phq9Assessment {
  const load = {
    interest_loss: clamp01((-psychology.mood_valence + psychology.loneliness) / 1.8 + eventBias(recentEvents, "exam_failure", 0.08)),
    depressed_mood: clamp01((-psychology.mood_valence + psychology.anxiety) / 1.8 + personality.neuroticism * 0.18),
    sleep_problem: clamp01((psychology.stress + psychology.anxiety) / 1.8 + eventBias(recentEvents, "rumor_spread", 0.08)),
    fatigue: clamp01((1 - psychology.energy + psychology.stress) / 1.8),
    appetite_change: clamp01((psychology.stress + psychology.anxiety) / 2),
    low_self_worth: clamp01(((1 - psychology.self_esteem) + personality.neuroticism) / 2 + backgroundLifeEvents.length * 0.05),
    concentration_issue: clamp01((psychology.stress + (1 - psychology.energy)) / 2),
    psychomotor_change: clamp01((psychology.anxiety + psychology.stress) / 2),
    self_harm_risk: clamp01(((-psychology.mood_valence) + (1 - psychology.self_esteem) + psychology.loneliness) / 3.2),
  };
  const answers = Object.fromEntries(
    PHQ9_LABELS.map((label) => [label, scoreToAnswer(load[label])])
  ) as Record<string, "A" | "B" | "C" | "D">;
  const score = Object.values(answers).reduce((total, answer) => total + answerToScore(answer), 0);
  return {
    checkpoint,
    score,
    severity: scoreToSeverity(score),
    answers,
  };
}

function renderPsychology(psychology: Psychology) {
  return (
    <Space direction="vertical" size="small" style={{ width: "100%" }}>
      <div>
        <Typography.Text>Mood</Typography.Text>
        <Progress percent={Math.round(((psychology.mood_valence + 1) / 2) * 100)} showInfo={false} strokeColor="#22c55e" />
      </div>
      <div>
        <Typography.Text>Stress</Typography.Text>
        <Progress percent={Math.round(psychology.stress * 100)} showInfo={false} strokeColor="#ef4444" />
      </div>
      <div>
        <Typography.Text>Self-esteem</Typography.Text>
        <Progress percent={Math.round(psychology.self_esteem * 100)} showInfo={false} strokeColor="#3b82f6" />
      </div>
      <div>
        <Typography.Text>Support</Typography.Text>
        <Progress percent={Math.round(psychology.support * 100)} showInfo={false} strokeColor="#8b5cf6" />
      </div>
      <div>
        <Typography.Text>Energy</Typography.Text>
        <Progress percent={Math.round(psychology.energy * 100)} showInfo={false} strokeColor="#f59e0b" />
      </div>
      <div>
        <Typography.Text>Anxiety</Typography.Text>
        <Progress percent={Math.round(psychology.anxiety * 100)} showInfo={false} strokeColor="#f97316" />
      </div>
      <div>
        <Typography.Text>Loneliness</Typography.Text>
        <Progress percent={Math.round(psychology.loneliness * 100)} showInfo={false} strokeColor="#64748b" />
      </div>
    </Space>
  );
}

function drawScene(context: CanvasRenderingContext2D, sceneId: SceneId) {
  const width = WIDTH * TILE;
  const height = HEIGHT * TILE;
  const gradient = context.createLinearGradient(0, 0, 0, height);
  if (sceneId === "classroom") {
    gradient.addColorStop(0, "#bde3ff");
    gradient.addColorStop(1, "#f5efe2");
  } else if (sceneId === "cafeteria") {
    gradient.addColorStop(0, "#fff0c2");
    gradient.addColorStop(1, "#f6dcc3");
  } else if (sceneId === "courtyard") {
    gradient.addColorStop(0, "#c9ecff");
    gradient.addColorStop(1, "#def7d1");
  } else if (sceneId === "class_group") {
    gradient.addColorStop(0, "#dce6ff");
    gradient.addColorStop(1, "#eef2ff");
  } else {
    gradient.addColorStop(0, "#d7d0c9");
    gradient.addColorStop(1, "#f3eadf");
  }
  context.fillStyle = gradient;
  context.fillRect(0, 0, width, height);

  for (let y = 0; y < HEIGHT; y += 1) {
    for (let x = 0; x < WIDTH; x += 1) {
      context.fillStyle =
        sceneId === "class_group"
          ? (x + y) % 2 === 0
            ? "#f8fafc"
            : "#eef2ff"
          : (x + y) % 2 === 0
            ? "rgba(255,255,255,0.15)"
            : "rgba(15,23,42,0.05)";
      roundRect(context, x * TILE + 2, y * TILE + 2, TILE - 4, TILE - 4, 10);
      context.fill();
    }
  }

  if (sceneId === "classroom") {
    drawDesk(context, 4 * TILE + 8, TILE + 10);
    drawDesk(context, 5 * TILE + 8, TILE + 10);
    drawDesk(context, 4 * TILE + 8, 3 * TILE + 10);
  } else if (sceneId === "cafeteria") {
    drawTable(context, TILE + 12, TILE + 12);
    drawTable(context, 4 * TILE + 12, TILE + 12);
    drawCounter(context, 5 * TILE + 12, 4 * TILE - 4);
  } else if (sceneId === "courtyard") {
    drawTree(context, TILE + 10, TILE + 10);
    drawTree(context, 6 * TILE + 8, TILE + 8);
    drawBench(context, 2 * TILE + 10, 4 * TILE + 18);
  } else if (sceneId === "dormitory") {
    drawBed(context, TILE + 8, TILE + 10);
    drawBed(context, 4 * TILE + 8, TILE + 10);
    drawLocker(context, 6 * TILE + 10, TILE + 16);
  } else if (sceneId === "class_group") {
    drawChatPanel(context, TILE + 12, TILE + 12);
  }

  SCENE_LAYOUTS[sceneId].exits.forEach((exit) => {
    const px = exit.x * TILE + 8;
    const py = exit.y * TILE + 8;
    context.fillStyle = "rgba(59,130,246,0.25)";
    roundRect(context, px, py, 32, 32, 10);
    context.fill();
    context.strokeStyle = "rgba(37,99,235,0.85)";
    context.lineWidth = 2;
    roundRect(context, px, py, 32, 32, 10);
    context.stroke();
    context.fillStyle = "#1d4ed8";
    context.font = "700 10px 'Segoe UI', 'PingFang SC', sans-serif";
    context.fillText("EXIT", px + 5, py + 19);
  });

  context.fillStyle = "rgba(15,23,42,0.68)";
  roundRect(context, 12, 12, 180, 34, 14);
  context.fill();
  context.fillStyle = "#ffffff";
  context.font = "600 15px 'Segoe UI', 'PingFang SC', sans-serif";
  context.fillText(SCENE_LAYOUTS[sceneId].title, 24, 33);
}

function drawActor(context: CanvasRenderingContext2D, actor: Actor, selected: boolean, controlled: boolean) {
  const px = actor.x * TILE;
  const py = actor.y * TILE;
  if (selected || controlled) {
    context.fillStyle = controlled ? "rgba(250,204,21,0.22)" : "rgba(255,255,255,0.22)";
    context.beginPath();
    context.arc(px + 24, py + 24, 22, 0, Math.PI * 2);
    context.fill();
  }

  context.fillStyle = "rgba(15,23,42,0.18)";
  context.beginPath();
  context.ellipse(px + 24, py + 42, 13, 5, 0, 0, Math.PI * 2);
  context.fill();

  context.fillStyle = shade(actor.color, -55);
  context.fillRect(px + 17, py + 24, 5, 14);
  context.fillRect(px + 26, py + 24, 5, 14);

  context.fillStyle = actor.color;
  roundRect(context, px + 12, py + 16, 24, 18, 7);
  context.fill();

  context.fillStyle = "#f1c8a8";
  context.beginPath();
  context.arc(px + 24, py + 13, 8, 0, Math.PI * 2);
  context.fill();

  context.fillStyle = shade(actor.color, -75);
  context.beginPath();
  context.arc(px + 24, py + 10, 9, Math.PI, Math.PI * 2);
  context.fill();

  context.fillStyle = "#ffffff";
  context.font = "600 11px 'Segoe UI', 'PingFang SC', sans-serif";
  context.textAlign = "center";
  context.fillText(actor.name, px + 24, py + 58);
  context.textAlign = "left";
  if (actor.bubble) {
    context.fillStyle = "rgba(255,255,255,0.95)";
    roundRect(context, px - 6, py - 30, 154, 24, 10);
    context.fill();
    context.fillStyle = "#0f172a";
    context.font = "500 12px 'Segoe UI', 'PingFang SC', sans-serif";
    context.fillText(actor.bubble.slice(0, 18), px + 4, py - 14);
  }
}

function drawDesk(context: CanvasRenderingContext2D, x: number, y: number) {
  context.fillStyle = "#6b4f3a";
  roundRect(context, x, y, 34, 20, 6);
  context.fill();
}

function drawTable(context: CanvasRenderingContext2D, x: number, y: number) {
  context.fillStyle = "#7c5a3c";
  roundRect(context, x, y, 42, 24, 6);
  context.fill();
}

function drawCounter(context: CanvasRenderingContext2D, x: number, y: number) {
  context.fillStyle = "#64748b";
  roundRect(context, x, y, 84, 30, 8);
  context.fill();
}

function drawBench(context: CanvasRenderingContext2D, x: number, y: number) {
  context.fillStyle = "#68472f";
  context.fillRect(x, y, 34, 6);
  context.fillRect(x + 4, y + 7, 4, 12);
  context.fillRect(x + 26, y + 7, 4, 12);
}

function drawTree(context: CanvasRenderingContext2D, x: number, y: number) {
  context.fillStyle = "#6d4b2e";
  context.fillRect(x + 8, y + 18, 8, 18);
  context.fillStyle = "#3c8d4e";
  context.beginPath();
  context.arc(x + 12, y + 14, 16, 0, Math.PI * 2);
  context.arc(x + 22, y + 18, 12, 0, Math.PI * 2);
  context.arc(x + 4, y + 20, 10, 0, Math.PI * 2);
  context.fill();
}

function drawBed(context: CanvasRenderingContext2D, x: number, y: number) {
  context.fillStyle = "#8b5a3c";
  roundRect(context, x, y, 54, 24, 6);
  context.fill();
  context.fillStyle = "#dbeafe";
  roundRect(context, x + 6, y + 4, 40, 14, 6);
  context.fill();
}

function drawLocker(context: CanvasRenderingContext2D, x: number, y: number) {
  context.fillStyle = "#64748b";
  roundRect(context, x, y, 28, 52, 6);
  context.fill();
}

function drawChatPanel(context: CanvasRenderingContext2D, x: number, y: number) {
  context.fillStyle = "rgba(15,23,42,0.75)";
  roundRect(context, x, y, 250, 190, 12);
  context.fill();
  context.fillStyle = "#f8fafc";
  context.font = "600 14px 'Segoe UI', 'PingFang SC', sans-serif";
  context.fillText("班级群消息流", x + 16, y + 24);
  context.font = "500 11px 'Segoe UI', 'PingFang SC', sans-serif";
  ["支持回复", "群体围观", "信息扩散", "风险提示"].forEach((line, index) => {
    context.fillText(`- ${line}`, x + 16, y + 54 + index * 26);
  });
}

function roundRect(context: CanvasRenderingContext2D, x: number, y: number, width: number, height: number, radius: number) {
  context.beginPath();
  context.moveTo(x + radius, y);
  context.lineTo(x + width - radius, y);
  context.quadraticCurveTo(x + width, y, x + width, y + radius);
  context.lineTo(x + width, y + height - radius);
  context.quadraticCurveTo(x + width, y + height, x + width - radius, y + height);
  context.lineTo(x + radius, y + height);
  context.quadraticCurveTo(x, y + height, x, y + height - radius);
  context.lineTo(x, y + radius);
  context.quadraticCurveTo(x, y, x + radius, y);
  context.closePath();
}

function inferDialogueMode(source: Actor, target: Actor, action: ActionName, currentEvent: EventName | null) {
  if (currentEvent === "friend_comfort" || ["comfort", "support_reply"].includes(action)) return "support";
  if (currentEvent === "rumor_spread" || action === "rumor_reply") return "rumor";
  if (currentEvent === "exam_failure" || currentEvent === "dorm_conflict" || ["withdraw", "conflict", "sit_alone"].includes(action)) return "pressure";
  if (target.psychology.support > 0.6 && source.psychology.stress > 0.5) return "support";
  return "peer_sync";
}

function resolveDialogueAction(sceneId: SceneId): ActionName {
  if (sceneId === "class_group") return "send_message";
  if (sceneId === "classroom") return "whisper";
  if (sceneId === "cafeteria") return "sit_chat";
  if (sceneId === "courtyard") return "group_talk";
  return "private_chat";
}

function nearestPeer(source: Actor, actors: Actor[]) {
  return actors
    .filter((actor) => actor.id !== source.id)
    .sort((a, b) => distance(a, source) - distance(b, source))[0];
}

function isActionAllowed(sceneId: SceneId, action: ActionName) {
  return SCENE_ACTIONS[sceneId].includes(action);
}

function applyPsychologyImpact(psychology: Psychology, impact: Partial<Psychology>, personality: Personality): Psychology {
  return {
    mood_valence: clampSigned(psychology.mood_valence + (impact.mood_valence ?? 0) * (1 - personality.neuroticism * 0.25)),
    stress: clamp01(psychology.stress + (impact.stress ?? 0) * (1 + personality.neuroticism * 0.2)),
    self_esteem: clamp01(psychology.self_esteem + (impact.self_esteem ?? 0)),
    support: clamp01(psychology.support + (impact.support ?? 0)),
    energy: clamp01(psychology.energy + (impact.energy ?? 0)),
    anxiety: clamp01(psychology.anxiety + (impact.anxiety ?? 0)),
    loneliness: clamp01(psychology.loneliness + (impact.loneliness ?? 0)),
  };
}

function mutatePsychology(psychology: Psychology, delta: { mood: number; stress: number; support: number }): Psychology {
  return {
    ...psychology,
    mood_valence: clampSigned(psychology.mood_valence + delta.mood),
    stress: clamp01(psychology.stress + delta.stress),
    support: clamp01(psychology.support + delta.support),
  };
}

function appendMemory(memory: string[], line: string) {
  return [...memory.slice(-7), line];
}

function eventBubble(eventName: EventName) {
  if (eventName === "exam_failure") return "成绩出来了…";
  if (eventName === "friend_comfort") return "有人在安慰我。";
  if (eventName === "dorm_conflict") return "宿舍气氛有点僵。";
  if (eventName === "rumor_spread") return "群里开始传话了。";
  return "辅导员来找我了。";
}

function scoreToAnswer(value: number): "A" | "B" | "C" | "D" {
  if (value < 0.25) return "A";
  if (value < 0.5) return "B";
  if (value < 0.75) return "C";
  return "D";
}

function answerToScore(answer: "A" | "B" | "C" | "D") {
  return answer === "A" ? 0 : answer === "B" ? 1 : answer === "C" ? 2 : 3;
}

function scoreToSeverity(score: number) {
  if (score >= 20) return "severe";
  if (score >= 15) return "moderately_severe";
  if (score >= 10) return "moderate";
  if (score >= 5) return "mild";
  return "minimal";
}

function eventBias(events: string[], name: string, bias: number) {
  return events.includes(name) ? bias : 0;
}

function formatSigned(value: number) {
  return value >= 0 ? `+${value}` : `${value}`;
}

function distance(a: { x: number; y: number }, b: { x: number; y: number }) {
  return Math.hypot(a.x - b.x, a.y - b.y);
}

function clampGrid(value: number, max: number) {
  return Math.max(0, Math.min(max - 1, value));
}

function clamp01(value: number) {
  return Math.max(0, Math.min(1, value));
}

function clampSigned(value: number) {
  return Math.max(-1, Math.min(1, value));
}

function shade(hex: string, amount: number) {
  const normalized = hex.replace("#", "");
  const value = Number.parseInt(normalized, 16);
  const r = clampChannel((value >> 16) + amount);
  const g = clampChannel(((value >> 8) & 0xff) + amount);
  const b = clampChannel((value & 0xff) + amount);
  return `rgb(${r}, ${g}, ${b})`;
}

function clampChannel(value: number) {
  return Math.max(0, Math.min(255, value));
}

function isTypingTarget(target: EventTarget | null) {
  if (!(target instanceof HTMLElement)) return false;
  const tagName = target.tagName.toLowerCase();
  return tagName === "input" || tagName === "textarea" || target.isContentEditable;
}
