"use client";

import { CopilotChat } from "@copilotkit/react-core/v2";
import { TOPICS } from "../lib/topics";
import { TOPIC_ICONS } from "./Icons";
import { AttachmentUpload } from "./AttachmentUpload";
import { AGENT_ID, useSupportActions } from "./useSupportActions";

const LABELS = {
  chatInputPlaceholder: "Décrivez votre incident…",
  welcomeMessageText: "Signaler un incident",
  chatInputToolbarSendButtonLabel: "Envoyer",
  chatInputToolbarStopButtonLabel: "Arrêter",
  assistantMessageToolbarCopyMessageLabel: "Copier",
  assistantMessageToolbarCopyCodeLabel: "Copier",
  assistantMessageToolbarCopyCodeCopiedLabel: "Copié",
  userMessageToolbarCopyMessageLabel: "Copier",
  userMessageToolbarEditMessageLabel: "Modifier",
  chatScrollToBottomLabel: "Aller au dernier message",
  chatConnectingLabel: "Connexion…",
  reasoningMessageThinkingLabel: "Recherche en cours…",
};

/** Écran initial : formulaire de signalement + demandes fréquentes. */
function IntakeScreen({ input }: { input?: React.ReactElement }) {
  const { ask, isRunning } = useSupportActions();

  return (
    <div className="intake">
      <section className="hero">
        <div className="hero-inner">
          <div className="hero-eyebrow">Centre de support informatique</div>
          <h1 className="hero-title">Signaler un incident</h1>
          <p className="hero-text">
            Décrivez le problème rencontré : symptômes, message d'erreur affiché, application ou
            équipement concerné.
          </p>
          <div className="intake-input">{input}</div>
          <AttachmentUpload />
        </div>
      </section>

      <div className="intake-body">
        <div className="intake-section">Demandes fréquentes</div>
        <div className="intake-grid">
          {TOPICS.map((t) => {
            const Icon = TOPIC_ICONS[t.id];
            return (
              <button
                key={t.id}
                type="button"
                className="request-card"
                disabled={isRunning}
                onClick={() => ask(t.message)}
              >
                <span className="request-icon">
                  <Icon size={20} />
                </span>
                <span className="request-text">
                  <span className="request-label">{t.label}</span>
                  <span className="request-hint">{t.hint}</span>
                </span>
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}

/** Masque les messages techniques de l'agent sans texte (ex. déclenchement de la recherche). */
// function hideEmptyAssistantMessages<T extends { role: string }>(messages: T[]): T[] {
//   return messages.filter((m) => {
//     if (m.role !== "assistant") return true;
//     const content = (m as { content?: unknown }).content;
//     return typeof content === "string" ? content.trim().length > 0 : Boolean(content);
//   });
// }

function hideEmptyAssistantMessages<T extends { role: string }>(messages: T[]): T[] {
  console.group("[FRONTEND] transformMessages");

  console.log("Nombre de messages reçus :", messages.length);

  messages.forEach((m, index) => {
    const content = (m as { content?: unknown }).content;

    console.log(`Message ${index + 1}:`, {
      role: m.role,
      content,
      contentType: typeof content,
    });
  });

  const filtered = messages.filter((m) => {
    if (m.role !== "assistant") return true;

    const content = (m as { content?: unknown }).content;

    return typeof content === "string"
      ? content.trim().length > 0
      : Boolean(content);
  });

  console.log("Nombre de messages après filtrage :", filtered.length);

  console.groupEnd();

  return filtered;
}


/** Bouton d'envoi textuel ; devient « Arrêter » pendant la rédaction d'une réponse. */
function SendButton({ children: _icon, ...props }: React.ButtonHTMLAttributes<HTMLButtonElement>) {
  const stopping = props["aria-label"] === LABELS.chatInputToolbarStopButtonLabel;
  return (
    <button {...props} type="button" className={stopping ? "send-btn is-stop" : "send-btn"}>
      {stopping ? "Arrêter" : "Envoyer"}
    </button>
  );
}

/** Indicateur affiché pendant la recherche et la rédaction (remplace le point noir). */
function AnalyzingIndicator() {
  return (
    <div className="analyzing" role="status">
      <span className="analyzing-dots" aria-hidden="true">
        <span />
        <span />
        <span />
      </span>
      Recherche de solutions dans la base de connaissances…
    </div>
  );
}

export function SupportChat() {
  return (
    <CopilotChat
      agentId={AGENT_ID}
      labels={LABELS}
      welcomeScreen={IntakeScreen}
      input={{ showDisclaimer: false, addMenuButton: "is-hidden", sendButton: SendButton }}
      messageView={{
        transformMessages: hideEmptyAssistantMessages,
        cursor: AnalyzingIndicator,
        assistantMessage: { toolbarVisible: false },
        userMessage: { toolbar: "is-hidden", messageRenderer: "user-bubble" },
      }}
      className="support-chat"
    />
  );
}
