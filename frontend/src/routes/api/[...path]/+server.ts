import { env } from '$env/dynamic/private';
import type { RequestHandler } from './$types';

const BACKEND_URL = env.BACKEND_URL || 'http://backend:8343';

// Headers to forward (exclude hop-by-hop headers)
const FORWARD_HEADERS = [
  'content-type',
  'content-length',
  'authorization',
  'accept',
  'accept-language',
  'cache-control',
  'pragma',
  'if-none-match',
  'if-modified-since',
];

function filterHeaders(headers: Headers): Headers {
  const filtered = new Headers();
  headers.forEach((value, key) => {
    if (FORWARD_HEADERS.includes(key.toLowerCase())) {
      filtered.set(key, value);
    }
  });
  return filtered;
}

async function proxyRequest(
  method: string,
  path: string,
  search: string,
  request: Request
): Promise<Response> {
  const backendUrl = `${BACKEND_URL}/api/${path}${search}`;
  
  try {
    const headers = filterHeaders(request.headers);
    
    const fetchOptions: RequestInit = {
      method,
      headers,
    };
    
    // Forward body for methods that have one
    if (['POST', 'PUT', 'PATCH'].includes(method)) {
      fetchOptions.body = await request.text();
    }
    
    const response = await fetch(backendUrl, fetchOptions);
    
    // Forward response headers
    const responseHeaders = new Headers();
    response.headers.forEach((value, key) => {
      if (!['transfer-encoding', 'connection'].includes(key.toLowerCase())) {
        responseHeaders.set(key, value);
      }
    });
    
    return new Response(response.body, {
      status: response.status,
      statusText: response.statusText,
      headers: responseHeaders,
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : 'Unknown error';
    return new Response(JSON.stringify({ 
      error: 'Backend unavailable', 
      details: message 
    }), {
      status: 502,
      headers: { 'content-type': 'application/json' },
    });
  }
}

export const GET: RequestHandler = async ({ params, request, url }) => {
  return proxyRequest('GET', params.path, url.search, request);
};

export const POST: RequestHandler = async ({ params, request, url }) => {
  return proxyRequest('POST', params.path, url.search, request);
};

export const PUT: RequestHandler = async ({ params, request, url }) => {
  return proxyRequest('PUT', params.path, url.search, request);
};

export const DELETE: RequestHandler = async ({ params, request, url }) => {
  return proxyRequest('DELETE', params.path, url.search, request);
};

export const PATCH: RequestHandler = async ({ params, request, url }) => {
  return proxyRequest('PATCH', params.path, url.search, request);
};
