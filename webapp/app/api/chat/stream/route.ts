import { NextRequest, NextResponse } from 'next/server';

export const runtime = 'nodejs';
// Prevent Next.js from caching this route
export const dynamic = 'force-dynamic';

export async function POST(req: NextRequest) {
  try {
    const body = await req.json();

    // Server-side API route must use Docker internal service name, NOT localhost
    // The browser uses NEXT_PUBLIC_BACKEND_URL, but this server code needs the internal service
    const BACKEND_URL = 'http://vulpix-backend:3000';
    const apiUrl = `${BACKEND_URL}/api/chat/stream`;

    console.log(`[API Proxy] Forwarding request to ${apiUrl}`);

    const response = await fetch(apiUrl, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Accept': 'text/event-stream',
      },
      body: JSON.stringify(body),
    });

    if (!response.ok) {
      console.error(`[API Proxy] Backend responded with ${response.status}`);
      return NextResponse.json(
        { error: `Backend error: ${response.statusText}` },
        { status: response.status }
      );
    }

    if (!response.body) {
      return NextResponse.json(
        { error: 'No response body from backend' },
        { status: 500 }
      );
    }

    // Proxy the stream
    return new NextResponse(response.body, {
      headers: {
        'Content-Type': 'text/event-stream',
        'Cache-Control': 'no-cache',
        'Connection': 'keep-alive',
      },
    });

  } catch (error) {
    console.error('[API Proxy] Error:', error);
    return NextResponse.json(
      { error: 'Internal Server Error' },
      { status: 500 }
    );
  }
}
