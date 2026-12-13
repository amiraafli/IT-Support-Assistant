
export async function POST(request: Request) {
  try {
    const formData = await request.formData();

    const base =
      process.env.AGENT_URL ?? "http://localhost:8000/";

    const response = await fetch(
      new URL("attachments", base),
      {
        method: "POST",
        body: formData,
      }
    );

    return new Response(await response.text(), {
      status: response.status,
      headers: {
        "Content-Type": "application/json",
      },
    });

  } catch {
    return Response.json(
      {
        detail: "Impossible de joindre le backend",
      },
      { status: 502 }
    );
  }
}
