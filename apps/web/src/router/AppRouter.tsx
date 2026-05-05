import { Layout, Menu } from "antd";
import { Link, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { DashboardPage } from "../pages/dashboard/DashboardPage";
import { ExperimentsPage } from "../pages/experiments/ExperimentsPage";
import { RunMonitorPage } from "../pages/run-monitor/RunMonitorPage";
import { ScenarioEditorPage } from "../pages/scenario-editor/ScenarioEditorPage";
import { SandboxPage } from "../pages/sandbox/SandboxPage";

const { Header, Content } = Layout;

export function AppRouter() {
  const location = useLocation();

  return (
    <Layout className="app-shell">
      <Header className="app-header">
        <div className="brand">Campus MAS Platform</div>
        <Menu
          theme="dark"
          mode="horizontal"
          selectedKeys={[location.pathname]}
          items={[
            { key: "/", label: <Link to="/">总览</Link> },
            { key: "/experiments", label: <Link to="/experiments">实验平台</Link> },
            { key: "/sandbox", label: <Link to="/sandbox">实时沙盘</Link> },
            { key: "/monitor", label: <Link to="/monitor">运行监控</Link> },
            { key: "/scenarios", label: <Link to="/scenarios">场景模板</Link> },
          ]}
        />
      </Header>
      <Content className="app-content">
        <Routes>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/experiments" element={<ExperimentsPage />} />
          <Route path="/sandbox" element={<SandboxPage />} />
          <Route path="/monitor" element={<RunMonitorPage />} />
          <Route path="/scenarios" element={<ScenarioEditorPage />} />
          <Route path="/replay" element={<Navigate to="/experiments" replace />} />
        </Routes>
      </Content>
    </Layout>
  );
}
