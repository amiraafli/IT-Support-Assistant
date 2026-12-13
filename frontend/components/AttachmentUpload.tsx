
"use client";

import { useState, useRef } from "react";

export function AttachmentUpload() {
  const inputRef = useRef<HTMLInputElement>(null);

  const [uploading, setUploading] = useState(false);
  const [status, setStatus] = useState("");
  const [success, setSuccess] = useState(false);

  async function uploadFile(file: File) {
    setSuccess(false);

    if (file.size > 10 * 1024 * 1024) {
      setStatus("Le fichier dépasse la limite de 10 Mo.");
      return;
    }

    setUploading(true);
    setStatus("Envoi vers Azure Blob Storage...");

    try {
      const formData = new FormData();
      formData.append("file", file);

      const response = await fetch("/api/attachments", {
        method: "POST",
        body: formData,
      });

      const result = await response.json();

      if (!response.ok) {
        throw new Error(
          result.detail || "Erreur lors de l'envoi"
        );
      }

      setSuccess(true);
      setStatus(
        `${file.name} — Stocké sur Azure Blob Storage`
      );

    } catch (error) {
      setStatus(
        error instanceof Error
          ? error.message
          : "Impossible d'envoyer le fichier"
      );
    } finally {
      setUploading(false);
    }
  }

  return (
    <div style={{ marginTop: 16 }}>
      <input
        ref={inputRef}
        type="file"
        accept=".png,.jpg,.jpeg,.pdf,.txt,.log"
        style={{ display: "none" }}
        onChange={(event) => {
          const file = event.target.files?.[0];

          if (file) {
            void uploadFile(file);
          }

          event.target.value = "";
        }}
      />

      <button
        type="button"
        className="btn-primary"
        disabled={uploading}
        onClick={() => inputRef.current?.click()}
      >
        {uploading
          ? "Envoi en cours..."
          : "📎 Joindre un fichier"}
      </button>

      <span
        style={{
          marginLeft: 12,
          fontSize: 12,
          color: "#65676b",
        }}
      >
        PDF, images, TXT, LOG — 10 Mo max.
      </span>

      {status && (
        <p
          role="status"
          style={{
            marginTop: 10,
            fontSize: 13,
            color: uploading
              ? "#65676b"
              : success
                ? "#218838"
                : "#dc3545",
          }}
        >
          {status}
        </p>
      )}
    </div>
  );
}
