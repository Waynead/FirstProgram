import { Card, Col, List, Row, Space, Tag, Typography } from "antd";
import { useEffect, useMemo, useState } from "react";
import { fetchScenes } from "../../api/platform";

export function ScenarioEditorPage() {
  const [scenes, setScenes] = useState<any[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  useEffect(() => {
    fetchScenes()
      .then((data) => {
        setScenes(data);
        if (data[0]?.id) {
          setSelectedId(data[0].id);
        }
      })
      .catch(() => setScenes([]));
  }, []);

  const selected = useMemo(
    () => scenes.find((item) => item.id === selectedId) ?? scenes[0] ?? null,
    [scenes, selectedId]
  );

  return (
    <Row gutter={[16, 16]}>
      <Col xs={24} lg={10}>
        <Card title="场景模板">
          <List
            dataSource={scenes}
            renderItem={(scene) => (
              <List.Item onClick={() => setSelectedId(scene.id)} style={{ cursor: "pointer" }}>
                <List.Item.Meta
                  title={
                    <Space wrap>
                      <span>{scene.name}</span>
                      <Tag>{scene.category}</Tag>
                      {scene.id === selectedId ? <Tag color="blue">当前查看</Tag> : null}
                    </Space>
                  }
                  description={scene.description}
                />
              </List.Item>
            )}
          />
        </Card>
      </Col>
      <Col xs={24} lg={14}>
        <Card title="场景研究说明">
          {selected ? (
            <Space direction="vertical" size="large" style={{ width: "100%" }}>
              <Typography.Paragraph>
                当前展示的不是单纯的“地图模板”，而是研究型场景单位。每个场景都承担不同的观察功能，
                用于分析压力事件、同伴支持和负性互动在不同校园空间中的发生方式。
              </Typography.Paragraph>

              <Card size="small" title="场景定位">
                <Typography.Paragraph><strong>名称：</strong>{selected.name}</Typography.Paragraph>
                <Typography.Paragraph><strong>类型：</strong>{selected.category}</Typography.Paragraph>
                <Typography.Paragraph><strong>作用：</strong>{selected.description}</Typography.Paragraph>
              </Card>

              <Row gutter={[12, 12]}>
                <Col xs={24} md={12}>
                  <Card size="small" title="可观测行为">
                    <Typography.Paragraph>{(selected.allowed_actions || []).join(" / ") || "暂无配置"}</Typography.Paragraph>
                  </Card>
                </Col>
                <Col xs={24} md={12}>
                  <Card size="small" title="研究意义">
                    <Typography.Paragraph>
                      {selected.id === "classroom" && "适合观察学业压力、课堂互动与短时情绪变化。"}
                      {selected.id === "dormitory" && "适合观察独处行为、宿舍冲突和支持性陪伴。"}
                      {selected.id === "class_group" && "适合观察线上传播、信息扩散和舆论影响。"}
                      {!["classroom", "dormitory", "class_group"].includes(selected.id) && "用于承载特定校园情境下的多智能体互动。"}
                    </Typography.Paragraph>
                  </Card>
                </Col>
              </Row>

              <Card size="small" title="适合回答的问题">
                <Typography.Paragraph>- 哪些场景更容易触发压力积累与负性互动？</Typography.Paragraph>
                <Typography.Paragraph>- 同伴支持在公共场景和私人场景中的效果是否一致？</Typography.Paragraph>
                <Typography.Paragraph>- 不同场景下的行为轨迹与 PHQ-9 结果是否存在对应关系？</Typography.Paragraph>
              </Card>
            </Space>
          ) : (
            <Typography.Text type="secondary">暂无场景数据</Typography.Text>
          )}
        </Card>
      </Col>
    </Row>
  );
}
