import "@fontsource-variable/anek-latin/standard.css";
import "@fontsource-variable/literata/opsz.css";
import "./styles.css";
import { lazy, Suspense } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Link, Route, Routes } from "react-router-dom";
import { Front } from "./screens/Home";
import { RunPage, RunReportPage, RunResultPage } from "./screens/Run";
import { DuelNew, DuelPage } from "./screens/Duel";
import { DuelReportPage, RevealPage } from "./screens/Reveal";
import { SoloList, SoloPage, SoloReportPage } from "./screens/Solo";

const stage = () => import("./screens/Stage"), extra = () => import("./screens/Extra");
const StageOpen = lazy(() => stage().then((m) => ({ default: m.StageOpen }))), StageScreen = lazy(() => stage().then((m) => ({ default: m.StageScreen })));
const LogPage = lazy(() => extra().then((m) => ({ default: m.LogPage }))), SamplePage = lazy(() => extra().then((m) => ({ default: m.SamplePage })));
const PaperPage = lazy(() => extra().then((m) => ({ default: m.PaperPage }))), SettingsPage = lazy(() => extra().then((m) => ({ default: m.SettingsPage })));
const path = () => import("./screens/Path"), cls = () => import("./screens/Class");
const PathPage = lazy(() => path().then((m) => ({ default: m.PathPage }))), LessonPage = lazy(() => path().then((m) => ({ default: m.LessonPage }))), HowPage = lazy(() => import("./screens/How").then((m) => ({ default: m.HowPage })));
const ClassHome = lazy(() => cls().then((m) => ({ default: m.ClassHome }))), ClassNew = lazy(() => cls().then((m) => ({ default: m.ClassNew }))), ClassOpen = lazy(() => cls().then((m) => ({ default: m.ClassOpen })));
const ClassPhone = lazy(() => cls().then((m) => ({ default: m.ClassPhone }))), ClassRemotePage = lazy(() => cls().then((m) => ({ default: m.ClassRemotePage }))), ClassScreen = lazy(() => cls().then((m) => ({ default: m.ClassScreen })));

const Lost = () => <main className="page still"><h1 className="big">No such matter is listed.</h1><Link className="btn" to="/">To today’s cause list</Link></main>;

createRoot(document.getElementById("root")!).render(
  <BrowserRouter>
    <Suspense fallback={null}>
      <Routes>
        <Route path="/" element={<Front />} />
        <Route path="/run/:id" element={<RunPage />} />
        <Route path="/run/:id/result" element={<RunResultPage />} />
        <Route path="/run/:id/report" element={<RunReportPage />} />
        <Route path="/duel/new" element={<DuelNew />} />
        <Route path="/d/:code" element={<DuelPage />} />
        <Route path="/d/:code/reveal" element={<RevealPage />} />
        <Route path="/d/:code/report" element={<DuelReportPage />} />
        <Route path="/solo" element={<SoloList />} />
        <Route path="/solo/:id" element={<SoloPage />} />
        <Route path="/solo/:id/report" element={<SoloReportPage />} />
        <Route path="/path" element={<PathPage />} />
        <Route path="/path/:id" element={<LessonPage />} />
        <Route path="/class" element={<ClassHome />} />
        <Route path="/class/new" element={<ClassNew />} />
        <Route path="/class/:code" element={<ClassScreen />} />
        <Route path="/class/:code/open" element={<ClassOpen />} />
        <Route path="/class/:code/remote" element={<ClassRemotePage />} />
        <Route path="/c/:code" element={<ClassPhone />} />
        <Route path="/how" element={<HowPage />} />
        <Route path="/stage" element={<StageOpen />} />
        <Route path="/stage/:code" element={<StageScreen />} />
        <Route path="/log/:ref" element={<LogPage />} />
        <Route path="/sample" element={<SamplePage />} />
        <Route path="/paper" element={<PaperPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="*" element={<Lost />} />
      </Routes>
    </Suspense>
  </BrowserRouter>,
);
