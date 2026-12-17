import { lazy, Suspense } from "react";
import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import { Loading } from "./components/ui";
import Home from "./pages/Home";
import { ProjectDetailPage, ProjectsPage } from "./pages/Projects";
import { BlogPage, PostPage } from "./pages/Blog";
import { AskPage, NotFound } from "./pages/Misc";

// Heavier, less-visited screens load on demand.
const Dashboard = lazy(() => import("./pages/Dashboard"));
const AdminLayout = lazy(() => import("./admin/AdminLayout"));
const AdminOverview = lazy(() => import("./admin/Overview"));
const ProjectsAdmin = lazy(() => import("./admin/Content").then((m) => ({ default: m.ProjectsAdmin })));
const ProjectEditor = lazy(() => import("./admin/Content").then((m) => ({ default: m.ProjectEditor })));
const PostsAdmin = lazy(() => import("./admin/Content").then((m) => ({ default: m.PostsAdmin })));
const PostEditor = lazy(() => import("./admin/Content").then((m) => ({ default: m.PostEditor })));
const MessagesAdmin = lazy(() => import("./admin/Inbox").then((m) => ({ default: m.MessagesAdmin })));
const MetricsAdmin = lazy(() => import("./admin/Inbox").then((m) => ({ default: m.MetricsAdmin })));

const fallback = (
  <div className="container" style={{ paddingTop: 48 }}>
    <Loading />
  </div>
);

export default function App() {
  return (
    <Suspense fallback={fallback}>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Home />} />
          <Route path="projects" element={<ProjectsPage />} />
          <Route path="projects/:slug" element={<ProjectDetailPage />} />
          <Route path="blog" element={<BlogPage />} />
          <Route path="blog/:slug" element={<PostPage />} />
          <Route path="dashboard" element={<Dashboard />} />
          <Route path="ask" element={<AskPage />} />
          <Route path="admin" element={<AdminLayout />}>
            <Route index element={<AdminOverview />} />
            <Route path="projects" element={<ProjectsAdmin />} />
            <Route path="projects/:slug" element={<ProjectEditor />} />
            <Route path="posts" element={<PostsAdmin />} />
            <Route path="posts/:slug" element={<PostEditor />} />
            <Route path="messages" element={<MessagesAdmin />} />
            <Route path="metrics" element={<MetricsAdmin />} />
          </Route>
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
    </Suspense>
  );
}
