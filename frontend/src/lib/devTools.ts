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
  { name: 'RabbitMQ', url: 'http://localhost:15673', description: 'Queues and background tasks' },
  { name: 'RustFS (S3)', url: 'http://localhost:19001', description: 'Uploaded photos' },
]
