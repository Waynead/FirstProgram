import { Card, Col, Divider, Progress, Row, Space, Statistic, Tag, Typography } from "antd";
import { useEffect, useState } from "react";
import { fetchOverview } from "../../api/platform";

export function DashboardPage() {
  const [overview, setOverview] = useState<any>(null);

  useEffect(() => {
    fetchOverview().then(setOverview).catch(() => setOverview(null));
  }, []);

  return (
    <div className="page-grid">
      <Card className="hero-card">
        <Space direction="vertical" size="middle" style={{ width: "100%" }}>
          <div className="tag-row">
            <Tag color="blue">Research Console</Tag>
            <Tag color="geekblue">Campus Simulation</Tag>
            <Tag color="cyan">PHQ-9 Assessment</Tag>
            <Tag color="green">Intervention Analysis</Tag>
          </div>
          <Typography.Title level={2} style={{ margin: 0 }}>
            青少年抑郁风险校园仿真研究平台
          </Typography.Title>
          <Typography.Paragraph style={{ marginBottom: 0 }}>
            当前版本面向导师验收，强调“实验配置、仿真运行、心理状态观测、结果分析”四个研究闭环。
            像素场景用于解释互动过程，核心目标是为青少年抑郁风险分析提供结构化实验数据，而不是单纯做成一个小游戏。
          </Typography.Paragraph>
        </Space>
      </Card>

      <Row gutter={[16, 16]}>
        <Col xs={24} md={8}>
          <Card><Statistic title="场景模板" value={overview?.stats?.sceneCount ?? "--"} suffix="个" /></Card>
        </Col>
        <Col xs={24} md={8}>
          <Card><Statistic title="实验配置" value={overview?.stats?.experimentCount ?? "--"} suffix="组" /></Card>
        </Col>
        <Col xs={24} md={8}>
          <Card><Statistic title="核心模块" value={overview?.stats?.coreModules ?? "--"} suffix="层" /></Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]}>
        <Col xs={24} lg={15}>
          <Card title="研究流程">
            <div className="page-grid">
              <Card size="small" title="1. 实验设计">
                <Typography.Paragraph>
                  设定群体规模、场景组合、压力事件、支持干预和评价指标，形成可重复的对照实验。
                </Typography.Paragraph>
              </Card>
              <Card size="small" title="2. 仿真运行">
                <Typography.Paragraph>
                  由多智能体在教室、宿舍、班级群等场景中互动，产生行为日志、问卷结果与心理状态变化。
                </Typography.Paragraph>
              </Card>
              <Card size="small" title="3. 指标观测">
                <Typography.Paragraph>
                  追踪 PHQ-9、压力、自尊、支持水平及高风险个体比例，观察负性情绪传播与缓冲机制。
                </Typography.Paragraph>
              </Card>
              <Card size="small" title="4. 结果分析">
                <Typography.Paragraph>
                  比较不同实验条件下的轨迹差异，并通过回放解释关键互动片段，为后续研究提供依据。
                </Typography.Paragraph>
              </Card>
            </div>
          </Card>
        </Col>
        <Col xs={24} lg={9}>
          <Card title="当前阶段完成度">
            <Space direction="vertical" style={{ width: "100%" }} size="large">
              <div>
                <Typography.Text>场景与实验配置</Typography.Text>
                <Progress percent={78} />
              </div>
              <div>
                <Typography.Text>心理状态与 PHQ-9 建模</Typography.Text>
                <Progress percent={74} status="active" />
              </div>
              <div>
                <Typography.Text>可视化回放与交互展示</Typography.Text>
                <Progress percent={80} />
              </div>
            </Space>
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]}>
        <Col xs={24} lg={12}>
          <Card title="可输出研究数据">
            <Typography.Paragraph>平台当前可输出以下结构化结果：</Typography.Paragraph>
            <Typography.Paragraph>- 行为日志：角色在不同场景中的决策与动作记录</Typography.Paragraph>
            <Typography.Paragraph>- 交互日志：谁影响了谁、影响类型和影响强度</Typography.Paragraph>
            <Typography.Paragraph>- 心理日志：压力、支持、自尊以及 PHQ-9 问卷结果</Typography.Paragraph>
            <Typography.Paragraph>- 干预日志：考试压力、朋友安慰、宿舍冲突等外部刺激记录</Typography.Paragraph>
            <Typography.Paragraph>- 回放帧：可用于答辩展示和因果过程解释</Typography.Paragraph>
          </Card>
        </Col>
        <Col xs={24} lg={12}>
          <Card title="当前研究问题">
            <Typography.Paragraph>
              1. 不同背景脆弱性和人格基线下，学生群体对考试失败、宿舍冲突、同伴支持的响应是否存在显著差异？
            </Typography.Paragraph>
            <Typography.Paragraph>
              2. 校园多场景互动中，负性情绪的扩散路径与支持性干预的缓冲效应能否通过结构化数据观察出来？
            </Typography.Paragraph>
            <Typography.Paragraph>
              3. PHQ-9 量表式评估结果能否与仿真中的行为轨迹结合，用于识别高风险个体与关键事件？
            </Typography.Paragraph>
          </Card>
        </Col>
      </Row>

      <Card title="中期阶段定位">
        <Typography.Paragraph>
          当前系统定位为“研究型仿真原型平台”：前端呈现为实验控制台，后端负责多智能体仿真、问卷评估和结构化结果输出。
          后续可在此基础上继续深化长期记忆、参数校准、批量实验与论文分析部分。
        </Typography.Paragraph>
        <Divider style={{ margin: "12px 0" }} />
        {(overview?.milestones ?? []).map((item: string) => (
          <Typography.Paragraph key={item}>- {item}</Typography.Paragraph>
        ))}
      </Card>
    </div>
  );
}
