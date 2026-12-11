"use client";

import { useEffect, useState } from "react";
import ChatProvider, { useChat } from "@/providers/ChatProvider";
import Sidebar from "@/components/Sidebar";
import ChatArea from "@/components/ChatArea";
import { getConfigDefaults } from "@/lib/api";
import type { UserSettings } from "@/lib/types";

const DEFAULT_SETTINGS: UserSettings = {
  model: "qwen3.7-plus",
  searchDepth: "advanced",
  topK: 5,
};

function WorkspaceShell() {
  const [isSidebarOpen, setIsSidebarOpen] = useState(true);
  const { sendMessage } = useChat();

  return (
    <div className="flex h-screen overflow-hidden bg-[#F8FAFC] dark:bg-[#0B0F17]">
      <Sidebar
        isOpen={isSidebarOpen}
        onClose={() => setIsSidebarOpen(false)}
        onQuickPrompt={(prompt) => sendMessage(prompt, { deepThink: false, webSearch: true })}
      />
      <ChatArea
        sidebarOpen={isSidebarOpen}
        onOpenSidebar={() => setIsSidebarOpen(true)}
      />
    </div>
  );
}

export default function Home() {
  const [settings, setSettings] = useState<UserSettings>(DEFAULT_SETTINGS);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    getConfigDefaults()
      .then((cfg) => {
        setSettings({
          model: cfg.default_model || "qwen3.7-plus",
          searchDepth: cfg.search_depth || "advanced",
          topK: cfg.top_k || 5,
        });
      })
      .catch(() => {
        // 用本地默认值
      })
      .finally(() => setLoaded(true));
  }, []);

  if (!loaded) {
    return (
      <div className="flex items-center justify-center h-screen bg-[#F8FAFC] dark:bg-[#0B0F17] text-sm text-slate-400">
        正在初始化投研工作台...
      </div>
    );
  }

  return (
    <ChatProvider settings={settings}>
      <WorkspaceShell />
    </ChatProvider>
  );
}
