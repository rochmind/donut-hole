import { env } from '$env/dynamic/private';
import type { RequestHandler } from './$types';

const BACKEND_URL = env.BACKEND_URL || 'http://backend:8343';

export const GET: RequestHandler = async () => {
  const backendUrl = `${BACKEND_URL}/gravity`;
  
  try {
    const response = await fetch(backendUrl);
    
    const headers = new Headers();
    response.headers.forEach((value, key) => {
      if (!['transfer-encoding', 'connection'].includes(key.toLowerCase())) {
        headers.set(key, value);
      }
    });
    
    return new Response(response.body, {
      status: response.status,
      statusText: response.statusText,
      headers,
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : 'Unknown error';
    return new Response(JSON.stringify({ 
      error: 'Gravity feed unavailable', 
      details: message 
    }), {
      status: 502,
      headers: { 'content-type': 'application/json' },
    });
  }
};
