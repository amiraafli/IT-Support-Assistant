"use client";

import { useCallback } from "react";
import { useAgent, useCopilotKit } from "@copilotkit/react-core/v2";

export const AGENT_ID = "it_support_agent";

/** Actions partagées par la barre latérale et l'en-tête. */
export function useSupportActions() {
  const { agent } = useAgent({ agentId: AGENT_ID });
  const { copilotkit } = useCopilotKit();

  const newConversation = useCallback(() => {
    agent.abortRun();
    agent.setMessages([]);
    agent.threadId = crypto.randomUUID();
  }, [agent]);

  
  const ask = useCallback(
    async (message: string) => {
      if (agent.isRunning) return;

      console.group("[FRONTEND] Envoi du message");

      console.log("Message utilisateur :", message);

      agent.addMessage({
        id: crypto.randomUUID(),
        role: "user",
        content: message,
      });

      console.log("Messages avant runAgent :", agent.messages);

      try {
        await copilotkit.runAgent({ agent });

        console.log("runAgent terminé");
        console.log("Messages après runAgent :", agent.messages);
      } catch (error) {
        console.error("Erreur runAgent :", error);
      } finally {
        console.groupEnd();
      }
    },
    [agent, copilotkit],
  );


  return { newConversation, ask, isRunning: agent.isRunning };
}
