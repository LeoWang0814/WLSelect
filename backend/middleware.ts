import { NextRequest, NextResponse } from "next/server";

const defaultAllowedOrigins = ["https://select.wlsa.club", "http://localhost:3000"];

function buildCorsHeaders(origin: string | null) {
  const configuredOrigin = process.env.FRONTEND_ORIGIN;
  const allowedOrigins = configuredOrigin ? [configuredOrigin, "http://localhost:3000"] : defaultAllowedOrigins;
  const allowOrigin = origin && allowedOrigins.includes(origin) ? origin : null;
  const headers = new Headers();

  if (allowOrigin) {
    headers.set("Access-Control-Allow-Origin", allowOrigin);
    headers.set("Access-Control-Allow-Credentials", "true");
    headers.set("Vary", "Origin");
  }

  headers.set("Access-Control-Allow-Methods", "GET,POST,PATCH,PUT,DELETE,OPTIONS");
  headers.set("Access-Control-Allow-Headers", "Content-Type, Authorization");

  return headers;
}

export function middleware(request: NextRequest) {
  const origin = request.headers.get("origin");
  const corsHeaders = buildCorsHeaders(origin);

  if (request.method === "OPTIONS") {
    return new NextResponse(null, {
      status: 204,
      headers: corsHeaders
    });
  }

  const response = NextResponse.next();
  corsHeaders.forEach((value, key) => {
    response.headers.set(key, value);
  });

  return response;
}

export const config = {
  matcher: "/api/:path*"
};
