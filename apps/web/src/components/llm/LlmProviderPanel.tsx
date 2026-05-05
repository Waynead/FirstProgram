import { Button, Card, Form, Input, List, Modal, Popconfirm, Select, Space, Switch, Tag, Typography, message } from "antd";
import { useEffect, useMemo, useState } from "react";
import {
  activateLlmProvider,
  createLlmProvider,
  deleteLlmProvider,
  fetchLlmProviders,
  type LlmProviderProfile,
  updateLlmProvider,
} from "../../api/platform";

type Mode = "create" | "edit";

type FormValues = {
  label: string;
  provider_type: string;
  base_url: string;
  model: string;
  api_key?: string;
  batch_enabled: boolean;
  interactive_enabled: boolean;
};

const PRESETS = [
  {
    key: "qwen-plus",
    label: "Qwen Plus",
    provider_type: "dashscope",
    base_url: "https://dashscope.aliyuncs.com/compatible-mode/v1",
    model: "qwen-plus",
  },
  {
    key: "deepseek-v4",
    label: "DeepSeek V4",
    provider_type: "deepseek",
    base_url: "https://api.deepseek.com/v1",
    model: "deepseek-v4",
  },
  {
    key: "mimo",
    label: "Mimo",
    provider_type: "custom",
    base_url: "",
    model: "mimo",
  },
];

export function LlmProviderPanel() {
  const [providers, setProviders] = useState<LlmProviderProfile[]>([]);
  const [activeProviderId, setActiveProviderId] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [open, setOpen] = useState(false);
  const [mode, setMode] = useState<Mode>("create");
  const [editing, setEditing] = useState<LlmProviderProfile | null>(null);
  const [form] = Form.useForm<FormValues>();

  useEffect(() => {
    void loadProviders();
  }, []);

  const activeProvider = useMemo(
    () => providers.find((item) => item.id === activeProviderId) ?? providers.find((item) => item.is_active) ?? null,
    [providers, activeProviderId]
  );

  async function loadProviders() {
    setLoading(true);
    try {
      const data = await fetchLlmProviders();
      setProviders(data.providers);
      setActiveProviderId(data.active_provider_id);
    } catch (error) {
      message.error("加载 LLM provider 失败");
    } finally {
      setLoading(false);
    }
  }

  function openCreate() {
    setMode("create");
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({
      label: "",
      provider_type: "dashscope",
      base_url: "https://dashscope.aliyuncs.com/compatible-mode/v1",
      model: "qwen-plus",
      api_key: "",
      batch_enabled: true,
      interactive_enabled: true,
    });
    setOpen(true);
  }

  function openEdit(provider: LlmProviderProfile) {
    setMode("edit");
    setEditing(provider);
    form.setFieldsValue({
      label: provider.label,
      provider_type: provider.provider_type,
      base_url: provider.base_url,
      model: provider.model,
      api_key: "",
      batch_enabled: provider.batch_enabled,
      interactive_enabled: provider.interactive_enabled,
    });
    setOpen(true);
  }

  function applyPreset(key: string) {
    const preset = PRESETS.find((item) => item.key === key);
    if (!preset) return;
    form.setFieldsValue({
      label: preset.label,
      provider_type: preset.provider_type,
      base_url: preset.base_url,
      model: preset.model,
    });
  }

  async function handleSubmit() {
    const values = await form.validateFields();
    setSubmitting(true);
    try {
      if (mode === "create") {
        await createLlmProvider({
          ...values,
          api_key: values.api_key || "",
        });
        message.success("已创建新的 LLM provider");
      } else if (editing) {
        await updateLlmProvider(editing.id, {
          ...values,
          api_key: values.api_key || undefined,
        });
        message.success("LLM provider 已更新");
      }
      setOpen(false);
      await loadProviders();
    } catch {
      message.error(mode === "create" ? "创建 provider 失败" : "更新 provider 失败");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleActivate(providerId: string) {
    try {
      const data = await activateLlmProvider(providerId);
      setProviders(data.providers);
      setActiveProviderId(data.active_provider_id);
      message.success("已切换当前模型配置");
    } catch {
      message.error("切换 provider 失败");
    }
  }

  async function handleDelete(providerId: string) {
    try {
      const data = await deleteLlmProvider(providerId);
      setProviders(data.providers);
      setActiveProviderId(data.active_provider_id);
      message.success("已删除 provider");
    } catch {
      message.error("删除 provider 失败");
    }
  }

  return (
    <>
      <Card
        title="LLM Provider Switch"
        extra={
          <Space>
            <Button onClick={loadProviders} loading={loading}>
              Refresh
            </Button>
            <Button type="primary" onClick={openCreate}>
              New API
            </Button>
          </Space>
        }
      >
        <Space direction="vertical" size="middle" style={{ width: "100%" }}>
          <div>
            <Typography.Text strong>当前激活：</Typography.Text>
            {activeProvider ? (
              <Space wrap>
                <Tag color="blue">{activeProvider.label}</Tag>
                <Tag>{activeProvider.model}</Tag>
                <Tag>{activeProvider.provider_type}</Tag>
              </Space>
            ) : (
              <Tag>environment fallback</Tag>
            )}
          </div>

          <List
            loading={loading}
            dataSource={providers}
            locale={{ emptyText: "暂无前端配置的 provider，将回退到环境变量" }}
            renderItem={(item) => (
              <List.Item
                actions={[
                  item.is_active ? (
                    <Tag color="green" key="active">
                      active
                    </Tag>
                  ) : (
                    <Button size="small" key="activate" onClick={() => handleActivate(item.id)}>
                      Activate
                    </Button>
                  ),
                  <Button size="small" key="edit" onClick={() => openEdit(item)}>
                    Edit
                  </Button>,
                  <Popconfirm
                    key="delete"
                    title="确认删除这个 provider 吗？"
                    description="删除后将不再能通过前端切换到它。"
                    onConfirm={() => void handleDelete(item.id)}
                  >
                    <Button size="small" danger>
                      Delete
                    </Button>
                  </Popconfirm>,
                ]}
              >
                <List.Item.Meta
                  title={
                    <Space wrap>
                      <Typography.Text strong>{item.label}</Typography.Text>
                      <Tag>{item.model}</Tag>
                      <Tag>{item.provider_type}</Tag>
                    </Space>
                  }
                  description={
                    <Space direction="vertical" size={2}>
                      <Typography.Text type="secondary">{item.base_url}</Typography.Text>
                      <Typography.Text type="secondary">API Key: {item.api_key_masked}</Typography.Text>
                      <Space wrap>
                        <Tag color={item.batch_enabled ? "blue" : "default"}>batch {item.batch_enabled ? "on" : "off"}</Tag>
                        <Tag color={item.interactive_enabled ? "blue" : "default"}>
                          interactive {item.interactive_enabled ? "on" : "off"}
                        </Tag>
                      </Space>
                    </Space>
                  }
                />
              </List.Item>
            )}
          />
        </Space>
      </Card>

      <Modal
        title={mode === "create" ? "新建 LLM Provider" : "编辑 LLM Provider"}
        open={open}
        confirmLoading={submitting}
        onCancel={() => setOpen(false)}
        onOk={() => void handleSubmit()}
        destroyOnClose
      >
        <Space direction="vertical" size="middle" style={{ width: "100%" }}>
          <Select
            placeholder="快速套用预设"
            options={PRESETS.map((item) => ({ label: item.label, value: item.key }))}
            onChange={applyPreset}
            allowClear
          />

          <Form form={form} layout="vertical" preserve={false}>
            <Form.Item name="label" label="显示名称" rules={[{ required: true, message: "请输入显示名称" }]}>
              <Input placeholder="例如：Qwen Plus / DeepSeek / Mimo" />
            </Form.Item>
            <Form.Item name="provider_type" label="Provider 类型" rules={[{ required: true, message: "请输入 provider 类型" }]}>
              <Input placeholder="dashscope / deepseek / custom" />
            </Form.Item>
            <Form.Item name="base_url" label="Base URL" rules={[{ required: true, message: "请输入 Base URL" }]}>
              <Input placeholder="https://dashscope.aliyuncs.com/compatible-mode/v1" />
            </Form.Item>
            <Form.Item name="model" label="Model" rules={[{ required: true, message: "请输入模型名" }]}>
              <Input placeholder="qwen-plus / deepseek-v4 / mimo" />
            </Form.Item>
            <Form.Item
              name="api_key"
              label={mode === "create" ? "API Key" : `API Key（当前：${editing?.api_key_masked || "已掩码"}）`}
              rules={mode === "create" ? [{ required: true, message: "请输入 API Key" }] : []}
              extra={mode === "edit" ? "留空表示保持原有 API Key，不会回显真实值。" : "输入后只会在后端保存，前端列表中仅显示掩码。"}
            >
              <Input.Password placeholder={mode === "create" ? "输入新的 API Key" : "留空则不修改"} />
            </Form.Item>
            <Form.Item name="batch_enabled" label="允许批量实验远程调用" valuePropName="checked">
              <Switch />
            </Form.Item>
            <Form.Item name="interactive_enabled" label="允许实时交互远程调用" valuePropName="checked">
              <Switch />
            </Form.Item>
          </Form>
        </Space>
      </Modal>
    </>
  );
}

