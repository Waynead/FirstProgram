import {
  Alert,
  Button,
  Card,
  Col,
  Descriptions,
  Empty,
  Input,
  InputNumber,
  List,
  Popconfirm,
  Progress,
  Row,
  Select,
  Slider,
  Space,
  Statistic,
  Table,
  Tag,
  Timeline,
  Typography,
  message,
} from "antd";
import { useEffect, useMemo, useState } from "react";
import ReactECharts from "echarts-for-react";
import { createRun, fetchExperiments, fetchRunResult, fetchRunSummary, injectEvent, saveLatestRunRecord } from "../../api/platform";
import { LlmProviderPanel } from "../../components/llm/LlmProviderPanel";
import { PixelReplayCanvas } from "../../components/scene/PixelReplayCanvas";
import type { MentalLog, ReplayResult } from "../../types/replay";

const CORE_INDICATORS = ["PHQ-9", "压力", "自尊", "支持感", "高风险比例"];
const SYMPTOM_LABELS: Record<string, string> = {
  interest_loss: "兴趣减退",
  depressed_mood: "情绪低落",
  sleep_problem: "睡眠问题",
  fatigue: "疲惫乏力",
  appetite_change: "食欲变化",
  low_self_worth: "自我否定",
  concentration_issue: "注意困难",
  psychomotor_change: "动作变化",
  self_harm_risk: "消极风险",
};

type ExperimentOption = {
  id: string;
  name: string;
  description?: string;
  scene_sequence?: string[];
  scenes?: string[];
  time_step_minutes?: number;
  runtime_event_plan?: Array<{ event?: string; type?: string }>;
  events?: string[];
};

type StageRecord = {
  label: string;
  detail: string;
};

export function ExperimentsPage() {
  const [items, setItems] = useState<ExperimentOption[]>([]);
  const [selectedId, setSelectedId] = useState<string>("baseline");
  const [runningId, setRunningId] = useState<string | null>(null);
  const [progress, setProgress] = useState(0);
  const [stageLog, setStageLog] = useState<StageRecord[]>([]);
  const [result, setResult] = useState<ReplayResult | null>(null);
  const [frameIndex, setFrameIndex] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [loading, setLoading] = useState(false);
  const [selectedAgentId, setSelectedAgentId] = useState<string | null>(null);

  // Pre-run event injection
  const [preRunEvents, setPreRunEvents] = useState<Array<{ step: number; event: string; type: string }>>([]);
  const [newEventStep, setNewEventStep] = useState<number>(0);
  const [newEventName, setNewEventName] = useState<string>("exam_failure");

  // Live injection (during run)
  const [liveEventName, setLiveEventName] = useState<string>("counselor_talk");
  const [activeRunId, setActiveRunId] = useState<string | null>(null);

  useEffect(() => {
    fetchExperiments()
      .then((data) => {
        setItems(data);
        setSelectedId((current) => current || data[0]?.id || "baseline");
      })
      .catch(() => setItems([]));
  }, []);

  useEffect(() => {
    if (!playing || !result?.replay_frames?.length) return;
    const timer = window.setInterval(() => {
      setFrameIndex((current) => (current >= result.replay_frames.length - 1 ? 0 : current + 1));
    }, 1200);
    return () => window.clearInterval(timer);
  }, [playing, result]);

  const selectedExperiment = useMemo(
    () => items.find((item) => item.id === selectedId) ?? items[0] ?? null,
    [items, selectedId]
  );

  const currentFrame = result?.replay_frames?.[frameIndex] ?? null;

  const currentStepMentalLogs = useMemo(
    () => (result?.mental_logs || []).filter((item) => item.step === currentFrame?.step),
    [result, currentFrame]
  );

  const populationAgents = useMemo(() => {
    if (!result) return [];
    const latestMental = new Map<string, MentalLog>();
    result.mental_logs.forEach((log) => {
      latestMental.set(log.agent_id, log);
    });
    const currentAgents = new Map((currentFrame?.agents || []).map((agent) => [agent.id, agent]));
    return Array.from(latestMental.entries())
      .map(([agentId, mental]) => {
        const frameAgent = currentAgents.get(agentId);
        return {
          agentId,
          name: frameAgent?.name || agentId,
          grade: frameAgent?.grade ?? null,
          major: frameAgent?.major || "--",
          severity: mental.phq9_severity,
          score: mental.phq9_score,
          stress: mental.mental_state.stress,
          scene: currentFrame?.scene?.name || "--",
          action: frameAgent?.action || "--",
        };
      })
      .sort((a, b) => b.score - a.score);
  }, [result, currentFrame]);

  useEffect(() => {
    if (!populationAgents.length) {
      setSelectedAgentId(null);
      return;
    }
    if (!selectedAgentId || !populationAgents.some((item) => item.agentId === selectedAgentId)) {
      setSelectedAgentId(populationAgents[0].agentId);
    }
  }, [populationAgents, selectedAgentId]);

  const selectedAgentMentalLogs = useMemo(
    () => (result?.mental_logs || []).filter((item) => item.agent_id === selectedAgentId),
    [result, selectedAgentId]
  );

  const selectedAgentCurrentMental = useMemo(
    () =>
      currentStepMentalLogs.find((item) => item.agent_id === selectedAgentId) ??
      selectedAgentMentalLogs[selectedAgentMentalLogs.length - 1] ??
      null,
    [currentStepMentalLogs, selectedAgentMentalLogs, selectedAgentId]
  );

  const selectedAgentFrame = useMemo(
    () => currentFrame?.agents.find((agent) => agent.id === selectedAgentId) ?? null,
    [currentFrame, selectedAgentId]
  );

  const selectedAgentAssessmentLogs = useMemo(
    () => (result?.phq9_assessment_logs || []).filter((item) => item.agent_id === selectedAgentId),
    [result, selectedAgentId]
  );

  const selectedAgentBehaviorLogs = useMemo(
    () => (result?.behavior_logs || []).filter((item) => item.agent_id === selectedAgentId).slice(-8).reverse(),
    [result, selectedAgentId]
  );

  const selectedAgentDialogueLogs = useMemo(
    () => (result?.dialogue_logs || []).filter((item) => item.agent_id === selectedAgentId).slice(-8).reverse(),
    [result, selectedAgentId]
  );

  const selectedAgentInteractionLogs = useMemo(
    () =>
      (result?.interaction_logs || [])
        .filter((item) => item.source === selectedAgentId || item.target === selectedAgentId)
        .slice(-10)
        .reverse(),
    [result, selectedAgentId]
  );

  const selectedAgentCausal = useMemo(
    () =>
      (result?.causal_chain || [])
        .filter(
          (item) =>
            item.effect_ref.includes(selectedAgentId || "") || item.cause_refs.some((ref) => ref.includes(selectedAgentId || ""))
        )
        .slice(0, 8),
    [result, selectedAgentId]
  );

  const chartData = useMemo(() => {
    const logs = result?.phq9_assessment_logs || [];
    if (!logs.length) {
      return { labels: [] as string[], avgScores: [] as number[], highRiskCounts: [] as number[] };
    }
    const grouped = new Map<string, { label: string; scores: number[]; highRisk: number }>();
    logs.forEach((item) => {
      const key = `${item.step}-${item.checkpoint}`;
      const bucket = grouped.get(key) ?? { label: item.checkpoint, scores: [], highRisk: 0 };
      bucket.scores.push(item.score);
      if (item.score >= 10) bucket.highRisk += 1;
      grouped.set(key, bucket);
    });
    const buckets = Array.from(grouped.values());
    return {
      labels: buckets.map((bucket) => bucket.label),
      avgScores: buckets.map((bucket) =>
        Number((bucket.scores.reduce((sum, score) => sum + score, 0) / bucket.scores.length).toFixed(2))
      ),
      highRiskCounts: buckets.map((bucket) => bucket.highRisk),
    };
  }, [result]);

  const severityDistribution = useMemo(() => {
    const distribution = { minimal: 0, mild: 0, moderate: 0, moderately_severe: 0, severe: 0 };
    (result?.phq9_assessment_logs || []).forEach((item) => {
      distribution[item.severity as keyof typeof distribution] += 1;
    });
    return distribution;
  }, [result]);

  const symptomBreakdown = useMemo(() => {
    if (!currentStepMentalLogs.length) {
      return { labels: [] as string[], values: [] as number[] };
    }
    const totals: Record<string, number> = {};
    Object.keys(SYMPTOM_LABELS).forEach((key) => {
      totals[key] = 0;
    });
    currentStepMentalLogs.forEach((item) => {
      Object.entries(item.phq9_profile).forEach(([key, value]) => {
        totals[key] += value;
      });
    });
    return {
      labels: Object.values(SYMPTOM_LABELS),
      values: Object.keys(SYMPTOM_LABELS).map((key) => Number((totals[key] / currentStepMentalLogs.length).toFixed(2))),
    };
  }, [currentStepMentalLogs]);

  const checkpointTimeline = useMemo(() => {
    return (result?.checkpoint_logs || []).map((item) => {
      const relatedAssessments = (result?.phq9_assessment_logs || []).filter((row) => row.step <= item.step);
      const peak = relatedAssessments.length ? Math.max(...relatedAssessments.map((row) => row.score)) : 0;
      return {
        ...item,
        riskLabel: peak >= 15 ? "高风险" : peak >= 10 ? "中风险" : "观察中",
      };
    });
  }, [result]);

  const generationStats = useMemo(() => {
    const logs = result?.interaction_logs || [];
    const total = logs.length;
    const remote = logs.filter((item) => item.provider === "remote").length;
    const fallback = logs.filter((item) => item.used_fallback).length;
    const cacheHit = logs.filter((item) => item.cache_hit).length;
    const providerMap = new Map<string, number>();
    logs.forEach((item) => {
      const key = item.model || item.provider || "unknown";
      providerMap.set(key, (providerMap.get(key) || 0) + 1);
    });
    return {
      total,
      remote,
      fallback,
      cacheHit,
      remoteRatio: total ? Number(((remote / total) * 100).toFixed(1)) : 0,
      fallbackRatio: total ? Number(((fallback / total) * 100).toFixed(1)) : 0,
      providers: Array.from(providerMap.entries()).sort((a, b) => b[1] - a[1]),
    };
  }, [result]);

  const globalGraphData = useMemo(() => {
    const nodes = new Map<string, { name: string; value: number }>();
    (result?.relation_snapshot || []).forEach((edge) => {
      nodes.set(edge.source, { name: edge.source, value: edge.weight + 5 });
      nodes.set(edge.target, { name: edge.target, value: edge.weight + 5 });
    });
    return {
      nodes: Array.from(nodes.values()),
      links: (result?.relation_snapshot || []).map((edge) => ({
        source: edge.source,
        target: edge.target,
        value: edge.weight,
      })),
    };
  }, [result]);

  const selectedAgentNetwork = useMemo(() => {
    const edges = (result?.relation_snapshot || []).filter(
      (edge) => edge.source === selectedAgentId || edge.target === selectedAgentId
    );
    const nodes = new Map<string, { name: string; value: number; category: number }>();
    edges.forEach((edge) => {
      const sourceCategory = edge.source === selectedAgentId ? 0 : 1;
      const targetCategory = edge.target === selectedAgentId ? 0 : 1;
      nodes.set(edge.source, { name: edge.source, value: edge.weight + 8, category: sourceCategory });
      nodes.set(edge.target, { name: edge.target, value: edge.weight + 8, category: targetCategory });
    });
    if (selectedAgentId && !nodes.has(selectedAgentId)) {
      nodes.set(selectedAgentId, { name: selectedAgentId, value: 12, category: 0 });
    }
    return {
      nodes: Array.from(nodes.values()),
      links: edges.map((edge) => ({
        source: edge.source,
        target: edge.target,
        value: edge.weight,
      })),
    };
  }, [result, selectedAgentId]);

  const currentSeverity = useMemo(() => {
    if (!currentStepMentalLogs.length) return "暂无";
    const worst = [...currentStepMentalLogs].sort((a, b) => severityRank(b.phq9_severity) - severityRank(a.phq9_severity))[0];
    return severityLabel(worst?.phq9_severity || "minimal");
  }, [currentStepMentalLogs]);

  const selectedPersonality = selectedAgentCurrentMental?.mental_state.personality || {};
  const selectedPsychology = selectedAgentCurrentMental?.mental_state || null;

  const personalityChart = useMemo(
    () => ({
      indicator: [
        { name: "开放性", max: 1 },
        { name: "尽责性", max: 1 },
        { name: "外向性", max: 1 },
        { name: "宜人性", max: 1 },
        { name: "神经质", max: 1 },
      ],
      values: [
        selectedPersonality.openness || 0,
        selectedPersonality.conscientiousness || 0,
        selectedPersonality.extraversion || 0,
        selectedPersonality.agreeableness || 0,
        selectedPersonality.neuroticism || 0,
      ],
    }),
    [selectedPersonality]
  );

  const currentPsychologyChart = useMemo(
    () => ({
      labels: ["情绪", "压力", "自尊", "支持", "精力", "焦虑", "孤独"],
      values: [
        selectedPsychology?.mood_valence ?? 0,
        selectedPsychology?.stress ?? 0,
        selectedPsychology?.self_esteem ?? 0,
        selectedPsychology?.support ?? 0,
        selectedPsychology?.energy ?? 0,
        selectedPsychology?.anxiety ?? 0,
        selectedPsychology?.loneliness ?? 0,
      ],
    }),
    [selectedPsychology]
  );

  const selectedAssessmentTrend = useMemo(
    () => ({
      labels: selectedAgentAssessmentLogs.map((item) => `${item.checkpoint}@${item.step}`),
      scores: selectedAgentAssessmentLogs.map((item) => item.score),
    }),
    [selectedAgentAssessmentLogs]
  );

  const selectedCurrentPhqProfile = useMemo(() => {
    if (!selectedAgentCurrentMental) {
      return { labels: [] as string[], values: [] as number[] };
    }
    return {
      labels: Object.values(SYMPTOM_LABELS),
      values: Object.keys(SYMPTOM_LABELS).map(
        (key) => selectedAgentCurrentMental.phq9_profile[key as keyof typeof selectedAgentCurrentMental.phq9_profile]
      ),
    };
  }, [selectedAgentCurrentMental]);

  const selectedTimeline = useMemo(() => {
    const items = selectedAgentMentalLogs.slice(-6).map((log) => ({
      color: log.phq9_score >= 15 ? "red" : log.phq9_score >= 10 ? "orange" : "blue",
      title: `T${log.step} · ${severityLabel(log.phq9_severity)}`,
      description: `压力 ${log.mental_state.stress.toFixed(2)} / 自尊 ${(log.mental_state.self_esteem ?? 0).toFixed(2)} / 支持 ${log.mental_state.support.toFixed(2)}`,
    }));
    const interactionItems = selectedAgentInteractionLogs.slice(0, 4).map((log) => ({
      color: log.impact.stress > 0 ? "red" : log.impact.support > 0 ? "green" : "gray",
      title: `T${log.step} · ${log.mode}`,
      description: `${log.source} -> ${log.target}：${log.content}`,
    }));
    return [...items, ...interactionItems].sort((a, b) => b.title.localeCompare(a.title));
  }, [selectedAgentMentalLogs, selectedAgentInteractionLogs]);

  const handleRun = async (experimentId: string) => {
    const experiment = items.find((item) => item.id === experimentId) ?? null;
    const plan = buildStages(experiment);
    setLoading(true);
    setRunningId(experimentId);
    setProgress(8);
    setStageLog([{ label: plan[0]?.title ?? "实验启动", detail: plan[0]?.description ?? "正在初始化实验..." }]);
    setResult(null);
    setFrameIndex(0);
    setPlaying(false);
    setSelectedAgentId(null);

    try {
      const created = await createRun(
        experimentId,
        Date.now(),
        preRunEvents.map((e) => ({ step: e.step, event: e.event, type: e.type }))
      );
      setActiveRunId(created.run_id);
      await waitForRunCompletion(created.run_id, plan);
      saveLatestRunRecord(experimentId, created.run_id);
      const payload = await fetchRunResult(created.run_id);
      setResult(payload);
      setProgress(100);
      setStageLog((logs) => [
        ...logs,
        { label: "实验完成", detail: `运行 ${created.run_id} 已完成，当前页面已加载本次回放、群体分析和个体追踪结果。` },
      ]);
      message.success(`实验完成：${created.run_id}`);
    } catch (error: any) {
      const detail = error?.response?.data?.detail || error?.message || "后端结果为空或请求超时";
      message.error(`实验运行失败：${detail}`);
      setStageLog((logs) => [...logs, { label: "运行失败", detail }]);
    } finally {
      setLoading(false);
      setRunningId(null);
      setActiveRunId(null);
    }
  };

  async function waitForRunCompletion(runId: string, plan: Array<{ title: string; description: string }>) {
    const startedAt = Date.now();
    while (Date.now() - startedAt < 15 * 60 * 1000) {
      const summary = await fetchRunSummary(runId);
      if (summary.status === "completed") return summary;
      if (summary.status === "failed") throw new Error(summary.error || "run_failed");
      setProgress((current) => Math.min(92, current + 4));
      setStageLog((logs) => {
        const nextIndex = Math.min(plan.length - 1, logs.length);
        const nextStage = plan[nextIndex];
        if (!nextStage || logs.some((item) => item.label === nextStage.title)) return logs;
        return [...logs, { label: nextStage.title, detail: nextStage.description }];
      });
      await new Promise((resolve) => window.setTimeout(resolve, 2000));
    }
    throw new Error("run_timeout");
  }

  return (
    <div className="page-grid">
      <Row gutter={[16, 16]}>
        <Col xs={24} xl={8}>
          <Card title="实验平台">
            <Space direction="vertical" size="large" style={{ width: "100%" }}>
              <LlmProviderPanel />
              <Select
                value={selectedId}
                onChange={setSelectedId}
                options={items.map((item) => ({ label: item.name, value: item.id }))}
                placeholder="选择实验方案"
              />

              {selectedExperiment ? (
                <>
                  <Descriptions bordered size="small" column={1}>
                    <Descriptions.Item label="实验名称">{selectedExperiment.name}</Descriptions.Item>
                    <Descriptions.Item label="实验目标">
                      {selectedExperiment.description || "对校园事件下的心理状态演化进行仿真分析"}
                    </Descriptions.Item>
                    <Descriptions.Item label="场景序列">
                      {(selectedExperiment.scene_sequence || selectedExperiment.scenes || []).join(" -> ") || "默认场景"}
                    </Descriptions.Item>
                    <Descriptions.Item label="时间步长">{`${selectedExperiment.time_step_minutes || 15} 分钟 / step`}</Descriptions.Item>
                    <Descriptions.Item label="事件计划">{formatEventPlan(selectedExperiment)}</Descriptions.Item>
                    <Descriptions.Item label="核心指标">{CORE_INDICATORS.join(" / ")}</Descriptions.Item>
                  </Descriptions>

                  <Row gutter={[12, 12]}>
                    <Col span={12}>
                      <Card size="small" title="实验假设">
                        <Typography.Paragraph style={{ marginBottom: 0 }}>
                          负性事件在高脆弱个体中更容易抬升 PHQ-9 与压力，同伴支持会产生缓冲效应。
                        </Typography.Paragraph>
                      </Card>
                    </Col>
                    <Col span={12}>
                      <Card size="small" title="检查点干预">
                        <Typography.Paragraph style={{ marginBottom: 0 }}>
                          系统会在关键事件和阈值时刻触发检查点，支持朋友安慰、辅导员谈话、群体广播等干预。
                        </Typography.Paragraph>
                      </Card>
                    </Col>
                  </Row>

                  <Card size="small" title="事件注入（运行前）">
                    <Space direction="vertical" size="small" style={{ width: "100%" }}>
                      <Space>
                        <InputNumber
                          min={0}
                          max={23}
                          value={newEventStep}
                          onChange={(v) => setNewEventStep(v ?? 0)}
                          placeholder="Step"
                          style={{ width: 70 }}
                        />
                        <Select
                          value={newEventName}
                          onChange={setNewEventName}
                          style={{ width: 160 }}
                          options={[
                            { label: "考试失败", value: "exam_failure" },
                            { label: "宿舍冲突", value: "dorm_conflict" },
                            { label: "谣言传播", value: "rumor_spread" },
                            { label: "朋友安慰", value: "friend_comfort" },
                            { label: "辅导员谈话", value: "counselor_talk" },
                            { label: "群体广播", value: "group_broadcast" },
                          ]}
                        />
                        <Button
                          size="small"
                          onClick={() => {
                            setPreRunEvents((prev) => [...prev, { step: newEventStep, event: newEventName, type: newEventName }]);
                          }}
                        >
                          添加
                        </Button>
                      </Space>
                      {preRunEvents.length > 0 && (
                        <List
                          size="small"
                          dataSource={preRunEvents}
                          renderItem={(item, index) => (
                            <List.Item
                              actions={[
                                <Button size="small" type="link" danger onClick={() => setPreRunEvents((prev) => prev.filter((_, i) => i !== index))}>
                                  删除
                                </Button>,
                              ]}
                            >
                              <Tag>Step {item.step}</Tag> {item.event}
                            </List.Item>
                          )}
                        />
                      )}
                    </Space>
                  </Card>

                  <Card size="small" title="运行控制">
                    <Space direction="vertical" size="middle" style={{ width: "100%" }}>
                      <Space>
                        <Button type="primary" loading={loading && runningId === selectedExperiment.id} onClick={() => handleRun(selectedExperiment.id)}>
                          启动并分析本次实验
                        </Button>
                        {preRunEvents.length > 0 && <Tag color="blue">{preRunEvents.length} 个注入事件</Tag>}
                      </Space>

                      {loading && runningId === selectedExperiment.id && (
                        <Card size="small" title="实时事件注入（运行中）">
                          <Space>
                            <Select
                              value={liveEventName}
                              onChange={setLiveEventName}
                              style={{ width: 140 }}
                              options={[
                                { label: "考试失败", value: "exam_failure" },
                                { label: "宿舍冲突", value: "dorm_conflict" },
                                { label: "谣言传播", value: "rumor_spread" },
                                { label: "朋友安慰", value: "friend_comfort" },
                                { label: "辅导员谈话", value: "counselor_talk" },
                                { label: "群体广播", value: "group_broadcast" },
                              ]}
                            />
                            <Popconfirm
                              title={`注入 "${liveEventName}" 到下一步？`}
                              onConfirm={async () => {
                                try {
                                  const res = await injectEvent(activeRunId || "", { event: liveEventName, type: liveEventName });
                                  if (res.ok) message.success(res.message);
                                } catch (err: any) {
                                  message.error(err?.response?.data?.detail || "注入失败");
                                }
                              }}
                              okText="注入"
                              cancelText="取消"
                            >
                              <Button size="small" danger>注入事件</Button>
                            </Popconfirm>
                          </Space>
                        </Card>
                      )}

                      {runningId === selectedExperiment.id || stageLog.length ? (
                        <>
                          <Progress percent={progress} status={runningId === selectedExperiment.id ? "active" : "success"} />
                          <Timeline
                            items={stageLog.map((item) => ({
                              children: (
                                <div>
                                  <Typography.Text strong>{item.label}</Typography.Text>
                                  <div>
                                    <Typography.Text type="secondary">{item.detail}</Typography.Text>
                                  </div>
                                </div>
                              ),
                            }))}
                          />
                        </>
                      ) : (
                        <Typography.Text type="secondary">
                          启动后会在当前页面持续展示运行阶段、生成进度、整体结果与个体分析。
                        </Typography.Text>
                      )}
                    </Space>
                  </Card>
                </>
              ) : (
                <Empty description="暂无实验配置" />
              )}
            </Space>
          </Card>
        </Col>

        <Col xs={24} xl={16}>
          <Card
            title="长时程实验分析"
            extra={
              <Space>
                <Button onClick={() => setPlaying((value) => !value)} disabled={!result}>
                  {playing ? "暂停回放" : "播放回放"}
                </Button>
              </Space>
            }
          >
            {!result ? (
              <Empty description="运行一次实验后，这里会直接展示本次回放、群体趋势和个体剖面。" />
            ) : (
              <Space direction="vertical" size="large" style={{ width: "100%" }}>
                <Row gutter={[16, 16]}>
                  <Col xs={24} lg={15}>
                    <PixelReplayCanvas frame={currentFrame || undefined} playing={playing} />
                    <div className="replay-timeline">
                      <Slider
                        min={0}
                        max={Math.max(0, result.replay_frames.length - 1)}
                        value={frameIndex}
                        onChange={setFrameIndex}
                      />
                    </div>
                  </Col>
                  <Col xs={24} lg={9}>
                    <Space direction="vertical" size="middle" style={{ width: "100%" }}>
                      <Card size="small" title="本次运行元数据">
                        <Space direction="vertical" size="small">
                          <Typography.Text>运行 ID：{result.run_id}</Typography.Text>
                          <Typography.Text>生成时间：{result.generated_at}</Typography.Text>
                          <Typography.Text>随机种子：{result.seed ?? result.summary.seed ?? "--"}</Typography.Text>
                          <Typography.Text copyable>{result.output_path || "未返回输出目录"}</Typography.Text>
                        </Space>
                      </Card>
                      {currentFrame?.checkpoint ? (
                        <Alert
                          type="warning"
                          showIcon
                          message="当前帧处于检查点"
                          description={`${currentFrame.checkpoint.reason}；已选择：${currentFrame.checkpoint.selected_intervention}`}
                        />
                      ) : null}
                      <Row gutter={[12, 12]}>
                        <Col span={12}><Card size="small"><Statistic title="智能体" value={result.summary.agentCount} /></Card></Col>
                        <Col span={12}><Card size="small"><Statistic title="交互记录" value={result.summary.interactionCount} /></Card></Col>
                        <Col span={12}><Card size="small"><Statistic title="问卷评估" value={result.summary.assessmentCount || 0} /></Card></Col>
                        <Col span={12}><Card size="small"><Statistic title="检查点" value={result.summary.checkpointCount || 0} /></Card></Col>
                        <Col span={24}><Card size="small"><Statistic title="当前步严重度" value={currentSeverity} /></Card></Col>
                      </Row>
                    </Space>
                  </Col>
                </Row>

                <Row gutter={[16, 16]}>
                  <Col xs={24} lg={14}>
                    <Card title="群体 PHQ-9 趋势与高风险人数">
                      <ReactECharts
                        style={{ height: 320 }}
                        option={{
                          tooltip: { trigger: "axis" },
                          legend: { data: ["平均得分", "高风险人数"] },
                          xAxis: { type: "category", data: chartData.labels },
                          yAxis: [{ type: "value", name: "score" }, { type: "value", name: "count" }],
                          series: [
                            { name: "平均得分", type: "line", smooth: true, data: chartData.avgScores, areaStyle: {} },
                            { name: "高风险人数", type: "bar", yAxisIndex: 1, data: chartData.highRiskCounts },
                          ],
                        }}
                      />
                    </Card>
                  </Col>
                  <Col xs={24} lg={10}>
                    <Card title="严重度分布">
                      <ReactECharts
                        style={{ height: 320 }}
                        option={{
                          tooltip: { trigger: "item" },
                          series: [
                            {
                              type: "pie",
                              radius: ["35%", "68%"],
                              data: [
                                { name: "轻微", value: severityDistribution.minimal },
                                { name: "轻度", value: severityDistribution.mild },
                                { name: "中度", value: severityDistribution.moderate },
                                { name: "中重度", value: severityDistribution.moderately_severe },
                                { name: "重度", value: severityDistribution.severe },
                              ],
                            },
                          ],
                        }}
                      />
                    </Card>
                  </Col>
                </Row>

                <Row gutter={[16, 16]}>
                  <Col xs={24} lg={14}>
                    <Card title="全局事件时间线">
                      {checkpointTimeline.length ? (
                        <Timeline
                          items={checkpointTimeline.map((item) => ({
                            color: item.riskLabel === "高风险" ? "red" : item.riskLabel === "中风险" ? "orange" : "blue",
                            children: (
                              <div className="analysis-timeline-item">
                                <Typography.Text strong>{`T${item.step} · ${item.schedule_block}`}</Typography.Text>
                                <div><Typography.Text>{item.reason}</Typography.Text></div>
                                <div>
                                  <Tag color="purple">{item.selected_intervention}</Tag>
                                  <Tag color={item.riskLabel === "高风险" ? "red" : item.riskLabel === "中风险" ? "orange" : "blue"}>
                                    {item.riskLabel}
                                  </Tag>
                                </div>
                              </div>
                            ),
                          }))}
                        />
                      ) : (
                        <Empty description="本次运行没有触发检查点" />
                      )}
                    </Card>
                  </Col>
                  <Col xs={24} lg={10}>
                    <Card title="全局关系网络">
                      <ReactECharts
                        style={{ height: 320 }}
                        option={{
                          tooltip: {},
                          series: [
                            {
                              type: "graph",
                              layout: "force",
                              roam: true,
                              label: { show: true },
                              data: globalGraphData.nodes,
                              links: globalGraphData.links,
                            },
                          ],
                        }}
                      />
                    </Card>
                  </Col>
                </Row>

                <Card title="当前帧群体症状画像">
                  <ReactECharts
                    style={{ height: 280 }}
                    option={{
                      xAxis: { type: "category", data: symptomBreakdown.labels, axisLabel: { interval: 0, rotate: 18 } },
                      yAxis: { type: "value", max: 3 },
                      series: [{ type: "bar", data: symptomBreakdown.values, itemStyle: { color: "#f97316" } }],
                    }}
                  />
                </Card>

                <Card title="LLM generation overview">
                  <Row gutter={[12, 12]}>
                    <Col xs={24} md={8}>
                      <Statistic title="Interaction total" value={generationStats.total} />
                    </Col>
                    <Col xs={24} md={8}>
                      <Statistic title="Remote ratio" value={generationStats.remoteRatio} suffix="%" />
                    </Col>
                    <Col xs={24} md={8}>
                      <Statistic title="Fallback ratio" value={generationStats.fallbackRatio} suffix="%" />
                    </Col>
                  </Row>
                  <Space wrap style={{ marginTop: 12 }}>
                    {generationStats.providers.length ? (
                      generationStats.providers.map(([provider, count]) => (
                        <Tag key={provider} color={provider === "fallback" ? "orange" : "blue"}>
                          {provider}: {count}
                        </Tag>
                      ))
                    ) : (
                      <Tag>no generation logs</Tag>
                    )}
                    <Tag color="geekblue">cache hit: {generationStats.cacheHit}</Tag>
                  </Space>
                </Card>

                <Row gutter={[16, 16]}>
                  <Col xs={24} lg={7}>
                    <Card title="全部角色">
                      <List
                        size="small"
                        dataSource={populationAgents}
                        renderItem={(item) => (
                          <List.Item
                            style={{
                              cursor: "pointer",
                              borderRadius: 8,
                              paddingInline: 12,
                              background: item.agentId === selectedAgentId ? "rgba(59, 130, 246, 0.08)" : undefined,
                            }}
                            onClick={() => setSelectedAgentId(item.agentId)}
                          >
                            <List.Item.Meta
                              title={
                                <Space>
                                  <Typography.Text strong>{item.name}</Typography.Text>
                                  <Tag color={item.score >= 15 ? "red" : item.score >= 10 ? "orange" : "blue"}>
                                    {severityLabel(item.severity)}
                                  </Tag>
                                </Space>
                              }
                              description={`${item.agentId} · PHQ-9 ${item.score} · ${item.action}`}
                            />
                          </List.Item>
                        )}
                      />
                    </Card>
                  </Col>
                  <Col xs={24} lg={17}>
                    {!selectedAgentCurrentMental ? (
                      <Card title="个体分析面板">
                        <Empty description="请选择一个角色查看个体仿真结果" />
                      </Card>
                    ) : (
                      <Space direction="vertical" size="large" style={{ width: "100%" }}>
                        <Card title={`个体分析面板 · ${selectedAgentFrame?.name || selectedAgentId}`}>
                          <Descriptions bordered size="small" column={2}>
                            <Descriptions.Item label="角色">{selectedAgentFrame?.name || selectedAgentId}</Descriptions.Item>
                            <Descriptions.Item label="编号">{selectedAgentId}</Descriptions.Item>
                            <Descriptions.Item label="年级">{selectedAgentFrame?.grade ?? "--"}</Descriptions.Item>
                            <Descriptions.Item label="专业">{selectedAgentFrame?.major || "--"}</Descriptions.Item>
                            <Descriptions.Item label="当前场景">{currentFrame?.scene.name || "--"}</Descriptions.Item>
                            <Descriptions.Item label="当前行为">{selectedAgentFrame?.action || "--"}</Descriptions.Item>
                            <Descriptions.Item label="当前目标">{selectedAgentFrame?.goal || "--"}</Descriptions.Item>
                            <Descriptions.Item label="背景脆弱性" span={2}>
                              {(selectedAgentCurrentMental.mental_state.background_life_events || []).join("、") || "无明显长期背景事件"}
                            </Descriptions.Item>
                          </Descriptions>
                        </Card>

                        <Row gutter={[16, 16]}>
                          <Col xs={24} lg={12}>
                            <Card title="OCEAN 人格画像">
                              <ReactECharts
                                style={{ height: 280 }}
                                option={{
                                  radar: { indicator: personalityChart.indicator },
                                  series: [{ type: "radar", data: [{ value: personalityChart.values, areaStyle: { opacity: 0.25 } }] }],
                                }}
                              />
                            </Card>
                          </Col>
                          <Col xs={24} lg={12}>
                            <Card title="当前心理状态快照">
                              <ReactECharts
                                style={{ height: 280 }}
                                option={{
                                  xAxis: { type: "category", data: currentPsychologyChart.labels, axisLabel: { interval: 0, rotate: 15 } },
                                  yAxis: { type: "value", min: -1, max: 1 },
                                  series: [{ type: "bar", data: currentPsychologyChart.values, itemStyle: { color: "#14b8a6" } }],
                                }}
                              />
                            </Card>
                          </Col>
                        </Row>

                        <Row gutter={[16, 16]}>
                          <Col xs={24} lg={12}>
                            <Card title="PHQ-9 历次评估">
                              <ReactECharts
                                style={{ height: 280 }}
                                option={{
                                  tooltip: { trigger: "axis" },
                                  xAxis: { type: "category", data: selectedAssessmentTrend.labels },
                                  yAxis: { type: "value", min: 0, max: 27 },
                                  series: [{ type: "line", smooth: true, data: selectedAssessmentTrend.scores, areaStyle: {} }],
                                }}
                              />
                            </Card>
                          </Col>
                          <Col xs={24} lg={12}>
                            <Card title="PHQ-9 条目分布">
                              <ReactECharts
                                style={{ height: 280 }}
                                option={{
                                  xAxis: { type: "category", data: selectedCurrentPhqProfile.labels, axisLabel: { interval: 0, rotate: 18 } },
                                  yAxis: { type: "value", min: 0, max: 3 },
                                  series: [{ type: "bar", data: selectedCurrentPhqProfile.values, itemStyle: { color: "#ef4444" } }],
                                }}
                              />
                            </Card>
                          </Col>
                        </Row>

                        <Row gutter={[16, 16]}>
                          <Col xs={24} lg={12}>
                            <Card title="关键事件时间线">
                              <Timeline
                                items={selectedTimeline.map((item) => ({
                                  color: item.color,
                                  children: (
                                    <div>
                                      <Typography.Text strong>{item.title}</Typography.Text>
                                      <div><Typography.Text type="secondary">{item.description}</Typography.Text></div>
                                    </div>
                                  ),
                                }))}
                              />
                            </Card>
                          </Col>
                          <Col xs={24} lg={12}>
                            <Card title="个体社交影响网络">
                              <ReactECharts
                                style={{ height: 300 }}
                                option={{
                                  tooltip: {},
                                  series: [
                                    {
                                      type: "graph",
                                      layout: "force",
                                      roam: true,
                                      label: { show: true },
                                      categories: [{ name: "selected" }, { name: "peer" }],
                                      data: selectedAgentNetwork.nodes,
                                      links: selectedAgentNetwork.links,
                                    },
                                  ],
                                }}
                              />
                            </Card>
                          </Col>
                        </Row>

                        <Row gutter={[16, 16]}>
                          <Col xs={24} lg={12}>
                            <Card title="最近行为与对话记录">
                              <List
                                size="small"
                                dataSource={[
                                  ...selectedAgentBehaviorLogs.map((item) => ({
                                    key: `b-${item.step}-${item.action}`,
                                    title: `T${item.step} · 行为 · ${item.action}`,
                                    description: `${item.goal} / ${item.plan} / ${item.reasoning}`,
                                  })),
                                  ...selectedAgentDialogueLogs.map((item) => ({
                                    key: `d-${item.step}-${item.interaction_id}`,
                                    title: `T${item.step} · 对话 · ${item.mode}`,
                                    description: item.content,
                                  })),
                                ]}
                                renderItem={(item) => (
                                  <List.Item>
                                    <List.Item.Meta title={item.title} description={item.description} />
                                  </List.Item>
                                )}
                              />
                            </Card>
                          </Col>
                          <Col xs={24} lg={12}>
                            <Card title="与该个体相关的因果链">
                              <List
                                size="small"
                                dataSource={selectedAgentCausal}
                                renderItem={(item) => (
                                  <List.Item>
                                    <List.Item.Meta title={`T${item.step} · ${item.effect_ref}`} description={item.explanation} />
                                  </List.Item>
                                )}
                              />
                            </Card>
                          </Col>
                        </Row>
                        <Card title="Interaction generation trace">
                          <List
                            size="small"
                            dataSource={selectedAgentInteractionLogs}
                            renderItem={(item) => (
                              <List.Item>
                                <List.Item.Meta
                                  title={
                                    <Space wrap>
                                      <Typography.Text strong>{`T${item.step} · ${item.mode}`}</Typography.Text>
                                      <Tag color={item.provider === "remote" ? "blue" : "orange"}>
                                        {item.model || item.provider || "unknown"}
                                      </Tag>
                                      {item.used_fallback ? <Tag color="red">fallback</Tag> : null}
                                      {item.cache_hit ? <Tag color="geekblue">cache</Tag> : null}
                                      {item.elapsed_ms ? <Tag>{item.elapsed_ms}ms</Tag> : null}
                                    </Space>
                                  }
                                  description={`${item.source} -> ${item.target}：${item.content}`}
                                />
                              </List.Item>
                            )}
                          />
                        </Card>
                      </Space>
                    )}
                  </Col>
                </Row>
              </Space>
            )}
          </Card>
        </Col>
      </Row>
    </div>
  );
}

function buildStages(experiment: ExperimentOption | null) {
  const scenes = (experiment?.scene_sequence || experiment?.scenes || []).join(" -> ") || "默认场景";
  const events = formatEventPlan(experiment);
  return [
    { title: "读取实验配置", description: `加载实验方案、场景序列与群体参数：${experiment?.name || "未命名实验"}` },
    { title: "初始化智能体群体", description: "生成差异化人格、背景脆弱性、心理基线与初始问卷状态。" },
    { title: "进入日程驱动场景", description: `本次实验会按完整白天推进场景：${scenes}` },
    { title: "注入运行时事件", description: `当前运行关注的外部刺激包括：${events}` },
    { title: "评估与结果输出", description: "执行 PHQ-9 评估、写入结构化日志并生成可视化回放结果。" },
  ];
}

function formatEventPlan(experiment: ExperimentOption | null) {
  const plan = experiment?.runtime_event_plan;
  if (Array.isArray(plan) && plan.length) {
    return plan.map((item) => item.event || item.type || "event").join(" / ");
  }
  if (plan && typeof plan === "object" && !Array.isArray(plan)) {
    const fixed = (plan as any).fixed || [];
    const dynamic = (plan as any).dynamic_rules || [];
    const fixedNames = fixed.map((item: any) => item.event || item.type || "event");
    const dynamicNames = dynamic.map((item: any) => item.event || item.id || "event");
    const all = [...fixedNames, ...dynamicNames];
    return all.length ? all.join(" / ") : "无显式事件";
  }
  return (experiment?.events || []).join(" / ") || "无显式事件";
}

function severityRank(level: string) {
  if (level === "severe") return 5;
  if (level === "moderately_severe") return 4;
  if (level === "moderate") return 3;
  if (level === "mild") return 2;
  return 1;
}

function severityLabel(level: string) {
  if (level === "severe") return "重度";
  if (level === "moderately_severe") return "中重度";
  if (level === "moderate") return "中度";
  if (level === "mild") return "轻度";
  return "轻微";
}
