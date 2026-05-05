import {
  Alert,
  Button,
  Card,
  Col,
  Empty,
  List,
  Progress,
  Row,
  Select,
  Slider,
  Space,
  Statistic,
  Table,
  Tabs,
  Tag,
  Timeline,
  Typography,
  message,
} from "antd";
import { useEffect, useMemo, useState } from "react";
import ReactECharts from "echarts-for-react";
import { useSearchParams } from "react-router-dom";
import { createRun, fetchExperiments, fetchRunResult, fetchRunSummary, saveLatestRunRecord } from "../../api/platform";
import { InteractiveCampusGame } from "../../components/scene/InteractiveCampusGame";
import { PixelReplayCanvas } from "../../components/scene/PixelReplayCanvas";
import type { ReplayResult } from "../../types/replay";

type ExperimentOption = {
  id: string;
  name: string;
  description?: string;
};

export function ReplayPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [experiments, setExperiments] = useState<ExperimentOption[]>([]);
  const [selectedExperiment, setSelectedExperiment] = useState<string>(searchParams.get("experiment") || "baseline");
  const [result, setResult] = useState<ReplayResult | null>(null);
  const [frameIndex, setFrameIndex] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    fetchExperiments()
      .then((data) => {
        setExperiments(data);
        const initialExperiment = searchParams.get("experiment") || data[0]?.id || "baseline";
        setSelectedExperiment(initialExperiment);
      })
      .catch(() => setExperiments([]));
  }, []);

  useEffect(() => {
    if (!playing || !result?.replay_frames?.length) return;
    const timer = window.setInterval(() => {
      setFrameIndex((current) => (current >= result.replay_frames.length - 1 ? 0 : current + 1));
    }, 1200);
    return () => window.clearInterval(timer);
  }, [playing, result]);

  useEffect(() => {
    const requestedExperiment = searchParams.get("experiment");
    const requestedRunId = searchParams.get("runId");
    if (requestedExperiment && requestedExperiment !== selectedExperiment) {
      setSelectedExperiment(requestedExperiment);
      return;
    }
    if (requestedRunId && requestedExperiment === selectedExperiment) {
      void loadRunResult(requestedRunId, selectedExperiment);
      return;
    }
    setResult(null);
    setFrameIndex(0);
  }, [selectedExperiment, searchParams]);

  const currentFrame = result?.replay_frames?.[frameIndex];
  const currentStepMentalLogs = useMemo(
    () => (result?.mental_logs || []).filter((item) => item.step === currentFrame?.step),
    [result, currentFrame]
  );

  const assessmentSummary = useMemo(() => {
    const logs = result?.phq9_assessment_logs || [];
    if (!logs.length) {
      return {
        labels: [] as string[],
        avgScores: [] as number[],
        highRiskCounts: [] as number[],
      };
    }
    const grouped = new Map<string, { scores: number[]; highRisk: number }>();
    logs.forEach((item) => {
      const key = `${item.step}-${item.checkpoint}`;
      const bucket = grouped.get(key) ?? { scores: [], highRisk: 0 };
      bucket.scores.push(item.score);
      if (item.score >= 10) bucket.highRisk += 1;
      grouped.set(key, bucket);
    });
    const labels: string[] = [];
    const avgScores: number[] = [];
    const highRiskCounts: number[] = [];
    grouped.forEach((value, key) => {
      const [, checkpoint] = key.split("-", 2);
      labels.push(checkpoint);
      avgScores.push(Number((value.scores.reduce((sum, score) => sum + score, 0) / value.scores.length).toFixed(2)));
      highRiskCounts.push(value.highRisk);
    });
    return { labels, avgScores, highRiskCounts };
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
      return { labels: [], values: [] };
    }
    const totals = {
      interest_loss: 0,
      depressed_mood: 0,
      sleep_problem: 0,
      fatigue: 0,
      appetite_change: 0,
      low_self_worth: 0,
      concentration_issue: 0,
      psychomotor_change: 0,
      self_harm_risk: 0,
    };
    currentStepMentalLogs.forEach((item) => {
      Object.entries(item.phq9_profile).forEach(([key, value]) => {
        totals[key as keyof typeof totals] += value;
      });
    });
    return {
      labels: ["兴趣减退", "情绪低落", "睡眠问题", "疲惫乏力", "食欲改变", "自我否定", "注意困难", "动作变化", "消极风险"],
      values: Object.values(totals).map((value) => Number((value / currentStepMentalLogs.length).toFixed(2))),
    };
  }, [currentStepMentalLogs]);

  const keyAgents = useMemo(() => {
    const agentBuckets = new Map<
      string,
      { scores: number[]; severity: string; checkpoints: Set<string> }
    >();
    (result?.phq9_assessment_logs || []).forEach((item) => {
      const bucket = agentBuckets.get(item.agent_id) ?? { scores: [], severity: item.severity, checkpoints: new Set<string>() };
      bucket.scores.push(item.score);
      if (severityRank(item.severity) > severityRank(bucket.severity)) {
        bucket.severity = item.severity;
      }
      bucket.checkpoints.add(item.checkpoint);
      agentBuckets.set(item.agent_id, bucket);
    });
    return Array.from(agentBuckets.entries())
      .map(([agentId, bucket]) => ({
        key: agentId,
        agentId,
        avgScore: Number((bucket.scores.reduce((sum, score) => sum + score, 0) / bucket.scores.length).toFixed(2)),
        peakScore: Math.max(...bucket.scores),
        severity: severityLabel(bucket.severity),
        checkpoints: bucket.checkpoints.size,
      }))
      .sort((a, b) => b.peakScore - a.peakScore)
      .slice(0, 8);
  }, [result]);

  const checkpointTimeline = useMemo(() => {
    return (result?.checkpoint_logs || []).map((item) => {
      const relatedAssessments = (result?.phq9_assessment_logs || []).filter((row) => row.step <= item.step);
      const currentPeak = relatedAssessments.length ? Math.max(...relatedAssessments.map((row) => row.score)) : 0;
      return {
        ...item,
        riskLabel: currentPeak >= 15 ? "高风险" : currentPeak >= 10 ? "中风险" : "观察中",
      };
    });
  }, [result]);

  const causalHighlights = useMemo(() => (result?.causal_chain || []).slice(0, 8), [result]);
  const interactionHighlights = useMemo(() => (result?.interaction_logs || []).slice(0, 8), [result]);

  const handleRunDemo = async () => {
    setLoading(true);
    setPlaying(false);
    setResult(null);
    setFrameIndex(0);
    try {
      const run = await createRun(selectedExperiment, Date.now());
      saveLatestRunRecord(selectedExperiment, run.run_id);
      await waitForRunCompletion(run.run_id);
      await loadRunResult(run.run_id, selectedExperiment, true);
      message.success(`已生成并载入本次仿真结果：${run.run_id}`);
    } catch (error: any) {
      const detail = error?.response?.data?.detail || error?.message || "后端结果为空或请求超时";
      message.error(`回放生成失败：${detail}`);
    } finally {
      setLoading(false);
    }
  };

  async function loadRunResult(runId: string, experimentId: string, forceMessage = false) {
    const payload = await fetchRunResult(runId);
    if (!payload?.replay_frames?.length) {
      throw new Error("empty_replay_frames");
    }
    setResult(payload);
    setFrameIndex(0);
    setSearchParams({ experiment: experimentId, runId });
    if (forceMessage) {
      message.success(`当前展示 ${experimentId} 的运行结果：${runId}`);
    }
  }

  async function waitForRunCompletion(runId: string) {
    const startedAt = Date.now();
    while (Date.now() - startedAt < 15 * 60 * 1000) {
      const summary = await fetchRunSummary(runId);
      if (summary.status === "completed") return summary;
      if (summary.status === "failed") throw new Error(summary.error || "run_failed");
      await new Promise((resolve) => window.setTimeout(resolve, 2000));
    }
    throw new Error("run_timeout");
  }

  const graphData = useMemo(() => {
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

  return (
    <Tabs
      defaultActiveKey="interactive"
      items={[
        {
          key: "interactive",
          label: "实时操控",
          children: (
            <Card title="实时交互沙盘">
              <Typography.Paragraph>
                这一模式用于观察局部因果链、角色状态和即时事件注入，更偏“研究者现场干预”和“答辩展示”。
              </Typography.Paragraph>
              <InteractiveCampusGame />
            </Card>
          ),
        },
        {
          key: "replay",
          label: "长时程实验分析",
          children: (
            <Row gutter={[16, 16]}>
              <Col span={24}>
                <Card
                  title="长时程实验分析台"
                  extra={
                    <Space>
                      <Select
                        value={selectedExperiment}
                        style={{ width: 220 }}
                        onChange={(value) => {
                          setSelectedExperiment(value);
                          setSearchParams({ experiment: value });
                          setResult(null);
                          setFrameIndex(0);
                        }}
                        options={experiments.map((item) => ({ label: item.name, value: item.id }))}
                      />
                      <Button type="primary" loading={loading} onClick={handleRunDemo}>
                        生成并分析本次实验
                      </Button>
                      <Button onClick={() => setPlaying((value) => !value)} disabled={!result}>
                        {playing ? "暂停回放" : "播放回放"}
                      </Button>
                    </Space>
                  }
                >
                  {!result ? (
                    <Empty description="先运行一次实验，再进入回放与结果分析。" />
                  ) : (
                    <Row gutter={[16, 16]}>
                      <Col xs={24} lg={15}>
                        <Card size="small" title="过程回放">
                          <PixelReplayCanvas frame={currentFrame} playing={playing} />
                          <div className="replay-timeline">
                            <Slider
                              min={0}
                              max={Math.max(0, result.replay_frames.length - 1)}
                              value={frameIndex}
                              onChange={setFrameIndex}
                            />
                          </div>
                          <Space wrap>
                            <Tag color="blue">{currentFrame?.scene.name || "--"}</Tag>
                            <Tag>{currentFrame?.time_label || "--"}</Tag>
                            <Tag color="purple">{currentFrame?.schedule_block || "--"}</Tag>
                            <Tag color={currentFrame?.event ? "red" : "default"}>{currentFrame?.event || "无事件"}</Tag>
                          </Space>
                        </Card>
                      </Col>
                      <Col xs={24} lg={9}>
                        <div className="analysis-side">
                          <Card size="small" title="本次运行元数据">
                            <Space direction="vertical" size="small">
                              <Typography.Text>实验：{selectedExperiment}</Typography.Text>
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
                              description={`${currentFrame.checkpoint.reason} ｜ 已选择：${currentFrame.checkpoint.selected_intervention}`}
                            />
                          ) : null}
                          <Row gutter={[12, 12]}>
                            <Col span={12}>
                              <Card size="small"><Statistic title="智能体" value={result.summary.agentCount} /></Card>
                            </Col>
                            <Col span={12}>
                              <Card size="small"><Statistic title="交互记录" value={result.summary.interactionCount} /></Card>
                            </Col>
                            <Col span={12}>
                              <Card size="small"><Statistic title="问卷评估" value={result.summary.assessmentCount || 0} /></Card>
                            </Col>
                            <Col span={12}>
                              <Card size="small"><Statistic title="检查点" value={result.summary.checkpointCount || 0} /></Card>
                            </Col>
                          </Row>
                        </div>
                      </Col>
                    </Row>
                  )}
                </Card>
              </Col>

              {result ? (
                <>
                  <Col xs={24} lg={14}>
                    <Card title="PHQ-9 平均得分与高风险数量">
                      <ReactECharts
                        style={{ height: 320 }}
                        option={{
                          tooltip: { trigger: "axis" },
                          legend: { data: ["平均得分", "高风险人数"] },
                          xAxis: { type: "category", data: assessmentSummary.labels },
                          yAxis: [{ type: "value", name: "score" }, { type: "value", name: "count" }],
                          series: [
                            { name: "平均得分", type: "line", smooth: true, data: assessmentSummary.avgScores, areaStyle: {} },
                            { name: "高风险人数", type: "bar", yAxisIndex: 1, data: assessmentSummary.highRiskCounts },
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

                  <Col span={24}>
                    <Card title="当前帧症状画像">
                      <ReactECharts
                        style={{ height: 300 }}
                        option={{
                          xAxis: { type: "category", data: symptomBreakdown.labels, axisLabel: { interval: 0, rotate: 18 } },
                          yAxis: { type: "value", name: "平均条目值", max: 3 },
                          series: [{ type: "bar", data: symptomBreakdown.values, itemStyle: { color: "#f97316" } }],
                        }}
                      />
                    </Card>
                  </Col>

                  <Col xs={24} lg={12}>
                    <Card title="检查点干预时间线">
                      {checkpointTimeline.length ? (
                        <Timeline
                          items={checkpointTimeline.map((item) => ({
                            color: item.riskLabel === "高风险" ? "red" : item.riskLabel === "中风险" ? "orange" : "blue",
                            children: (
                              <div className="analysis-timeline-item">
                                <Typography.Text strong>{`T${item.step} ｜ ${item.schedule_block}`}</Typography.Text>
                                <div>
                                  <Typography.Text>{item.reason}</Typography.Text>
                                </div>
                                <div>
                                  <Tag color="purple">{item.selected_intervention}</Tag>
                                  <Tag color={item.riskLabel === "高风险" ? "red" : item.riskLabel === "中风险" ? "orange" : "blue"}>{item.riskLabel}</Tag>
                                </div>
                              </div>
                            ),
                          }))}
                        />
                      ) : (
                        <Empty description="本次运行没有触发检查点。" />
                      )}
                    </Card>
                  </Col>
                  <Col xs={24} lg={12}>
                    <Card title="重点个体追踪">
                      <Table
                        size="small"
                        dataSource={keyAgents}
                        pagination={false}
                        columns={[
                          { title: "个体", dataIndex: "agentId" },
                          { title: "平均分", dataIndex: "avgScore" },
                          { title: "峰值", dataIndex: "peakScore" },
                          { title: "严重度", dataIndex: "severity" },
                          { title: "评估点", dataIndex: "checkpoints" },
                        ]}
                      />
                    </Card>
                  </Col>

                  <Col xs={24} lg={12}>
                    <Card title="关系网络变化">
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
                              data: graphData.nodes,
                              links: graphData.links,
                            },
                          ],
                        }}
                      />
                    </Card>
                  </Col>
                  <Col xs={24} lg={12}>
                    <Card title="关键因果链">
                      <List
                        size="small"
                        dataSource={causalHighlights}
                        renderItem={(item) => (
                          <List.Item>
                            <List.Item.Meta
                              title={`T${item.step} ｜ ${item.effect_ref}`}
                              description={item.explanation}
                            />
                          </List.Item>
                        )}
                      />
                    </Card>
                  </Col>

                  <Col xs={24} lg={12}>
                    <Card title="互动日志">
                      <List
                        size="small"
                        dataSource={interactionHighlights}
                        renderItem={(item) => (
                          <List.Item>
                            <List.Item.Meta
                              title={`${item.source} -> ${item.target} ｜ ${item.mode}`}
                              description={`${item.content} ｜ mood ${formatDelta(item.impact.mood)} / stress ${formatDelta(item.impact.stress)} / support ${formatDelta(item.impact.support)}`}
                            />
                          </List.Item>
                        )}
                      />
                    </Card>
                  </Col>
                  <Col xs={24} lg={12}>
                    <Card title="当前步心理压力概览">
                      <Space direction="vertical" size="small" style={{ width: "100%" }}>
                        {currentStepMentalLogs.slice(0, 6).map((item) => (
                          <div key={`${item.agent_id}-${item.step}`}>
                            <Typography.Text>{item.agent_id}</Typography.Text>
                            <Progress percent={Math.round(item.phq9_score / 27 * 100)} size="small" />
                          </div>
                        ))}
                      </Space>
                    </Card>
                  </Col>
                </>
              ) : null}
            </Row>
          ),
        },
      ]}
    />
  );
}

function formatDelta(value: number) {
  return value >= 0 ? `+${value}` : `${value}`;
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
