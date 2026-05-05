import { Alert, Card, Col, Row, Space, Tag, Typography } from "antd";
import { InteractiveCampusGame } from "../../components/scene/InteractiveCampusGame";

export function SandboxPage() {
  return (
    <div className="page-grid">
      <Row gutter={[16, 16]}>
        <Col span={24}>
          <Card title="实时交互沙盘">
            <Space direction="vertical" size="middle" style={{ width: "100%" }}>
              <Typography.Paragraph>
                这里是独立的实时操控页面。你可以以旁观者身份观察校园场景，也可以接管单个角色，查看其人格、心理状态、
                最近记忆和最新一次 PHQ-9 评估结果，并在当前场景内执行移动、切换场景、交互和事件注入。
              </Typography.Paragraph>
              <Space wrap>
                <Tag color="blue">旁观者/接管模式</Tag>
                <Tag color="purple">角色详情面板</Tag>
                <Tag color="gold">事件注入</Tag>
                <Tag color="green">单步推进</Tag>
                <Tag color="cyan">场景规则约束</Tag>
              </Space>
              <Alert
                type="info"
                showIcon
                message="实时模式说明"
                description="该页面用于观察局部因果链和角色即时反应；长时程实验的配置、运行和结果分析已合并到“实验平台”页面。"
              />
            </Space>
          </Card>
        </Col>
        <Col span={24}>
          <InteractiveCampusGame />
        </Col>
      </Row>
    </div>
  );
}
