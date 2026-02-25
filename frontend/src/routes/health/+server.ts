import { env } from '$env/dynamic/private';
import type { RequestHandler } from './$types';

const BACKEND_URL = env.BACKEND_URL || 'http://backend:8343';

export const GET: RequestHandler = async () => {
  const backendUrl = `${BACKEND_URL}/health`;
  
  try {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 5000);
    
    const response = await fetch(backendUrl, {
      signal: controller.signal,
    });
    
    clearTimeout(timeoutId);
    
    if (response.ok) {
      return new Response(JSON.stringify({
        status: 'healthy',
        backend: 'reachable',
        timestamp: new Date().toISOString(),
      }), {
        status: 200,
        headers: { 'content-type': 'application/json' },
      });
    } else {
      return new Response(JSON.stringify({
        status: 'degraded',
        backend: 'unhealthy',
        timestamp: new Date().toISOString(),
      }), {
        status: 503,
        headers: { 'content-type': 'application/json' },
      });
    }
  } catch (error) {
    return new Response(JSON.stringify({
      status: 'degraded',
      backend: 'unreachable',
      timestamp: new Date().toISOString(),
    }), {
      status: 503,
      headers: { 'content-type': 'application/json' },
    });
  }
};
