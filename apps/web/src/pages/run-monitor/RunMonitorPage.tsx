import { Alert, Card, Col, Progress, Row, Space, Statistic, Steps, Table, Tag, Timeline, Typography } from "antd";

export function RunMonitorPage() {
  const rows = [
    { key: "1", stage: "群体初始化", detail: "生成人格差异、背景脆弱性和心理基线", status: "完成" },
    { key: "2", stage: "场景装载", detail: "教室 / 宿舍 / 班级群场景进入运行态", status: "完成" },
    { key: "3", stage: "事件注入", detail: "考试失败、宿舍冲突、朋友安慰等事件进入时间步", status: "进行中" },
    { key: "4", stage: "问卷评估", detail: "对智能体执行 PHQ-9 作答与评分", status: "待观察" },
  ];

  return (
    <div className="page-grid">
      <Alert
        type="info"
        showIcon
        message="研究型运行监控"
        description="这一页现在更偏向实验监控台：用于向导师展示仿真不是黑盒动画，而是由群体初始化、事件调度、行为交互和量表评估共同驱动。"
      />

      <Row gutter={[16, 16]}>
        <Col xs={24} lg={10}>
          <Card title="仿真状态">
            <Space direction="vertical" style={{ width: "100%" }} size="large">
              <div>
                <Typography.Text>实验推进进度</Typography.Text>
                <Progress percent={72} status="active" />
              </div>
              <Row gutter={[12, 12]}>
                <Col span={12}>
                  <Card size="small"><Statistic title="当前场景" value="宿舍" /></Card>
                </Col>
                <Col span={12}>
                  <Card size="small"><Statistic title="当前时间步" value={9} suffix="/ 12" /></Card>
                </Col>
                <Col span={12}>
                  <Card size="small"><Statistic title="活跃事件" value={2} suffix="个" /></Card>
                </Col>
                <Col span={12}>
                  <Card size="small"><Statistic title="高风险个体" value={1} suffix="人" /></Card>
                </Col>
              </Row>
            </Space>
          </Card>
        </Col>
        <Col xs={24} lg={14}>
          <Card title="运行阶段">
            <Steps
              direction="vertical"
              current={2}
              items={[
                { title: "实验参数读取", description: "加载场景、事件、群体参数" },
                { title: "智能体状态初始化", description: "生成人格、背景经历和心理基线" },
                { title: "场景交互推进", description: "运行时事件与多智能体互动同步发生" },
                { title: "PHQ-9 评估", description: "按问卷作答方式更新当前风险结果" },
                { title: "日志输出与结果分析", description: "生成结构化结果和回放帧" },
              ]}
            />
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]}>
        <Col xs={24} lg={12}>
          <Card title="关键时间线">
            <Timeline
              items={[
                { children: "08:00 进入教室场景并完成群体初始化" },
                { children: "08:15 注入考试失败事件，部分个体压力上升" },
                { children: "08:25 班级群中出现负性传播与支持性互动" },
                { children: "08:35 进入宿舍场景，观察脆弱个体独处行为" },
                { children: "08:45 执行 PHQ-9 问卷评估并记录风险等级" },
              ]}
            />
          </Card>
        </Col>
        <Col xs={24} lg={12}>
          <Card title="当前监控重点">
            <Typography.Paragraph>- 是否出现负性情绪在多个个体之间传播</Typography.Paragraph>
            <Typography.Paragraph>- 是否存在同伴支持对压力的缓冲效应</Typography.Paragraph>
            <Typography.Paragraph>- 哪些个体因背景脆弱性更快进入高风险区间</Typography.Paragraph>
            <Typography.Paragraph>- 问卷评估结果是否能与行为轨迹对应起来</Typography.Paragraph>
          </Card>
        </Col>
      </Row>

      <Card title="当前运行表">
        <Table
          dataSource={rows}
          pagination={false}
          columns={[
            { title: "阶段", dataIndex: "stage" },
            { title: "说明", dataIndex: "detail" },
            {
              title: "状态",
              dataIndex: "status",
              render: (value: string) => {
                const color = value === "完成" ? "green" : value === "进行中" ? "blue" : "orange";
                return <Tag color={color}>{value}</Tag>;
              }
            }
          ]}
        />
      </Card>
    </div>
  );
}
