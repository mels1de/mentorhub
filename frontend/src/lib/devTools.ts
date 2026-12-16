/** Local helper services from compose.yaml (default ports). Import only via components/dev. */
export interface DevTool {
  name: string
  url: string
  description: string
}

export const MAILBOX_URL = 'http://localhost:8025'

export const DEV_TOOLS: readonly DevTool[] = [
  { name: 'Mailbox (Mailpit)', url: MAILBOX_URL, description: 'Every email the app sends' },
  {
    name: 'API docs (Swagger)',
    url: 'http://localhost:18000/docs',
    description: 'Try every endpoint',
  },
  { name: 'Flower', url: 'http://localhost:15555', description: 'Celery workers and every task' },
  {
    name: 'Grafana',
    url: 'http://localhost:13000',
    description: 'Metrics dashboard (after make obs-up)',
  },
  { name: 'RabbitMQ', url: 'http://localhost:15673', description: 'Queues (login from .env)' },
  { name: 'RustFS (S3)', url: 'http://localhost:19001', description: 'Uploaded photos' },
]
