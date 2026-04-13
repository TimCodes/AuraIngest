export interface ApiDocument {
  id: string
  original_filename: string
  file_type: string
  file_size_bytes: number
  created_at: string | null
  status: string
  metadata: Record<string, any>
}

export interface UploadResponse {
  document_id: string
  job_id: string
  status: string
  message: string
}

export interface JobStatus {
  job_id: string
  document_id: string
  status: string
  progress: number
  error_message: string | null
  created_at: string
  completed_at: string | null
}

export interface CrawlResponse {
  success: boolean
  url: string
  markdown: string | null
  title: string | null
  error: string | null
  metadata: Record<string, any>
}

export interface SearchResult {
  chunk_id: string
  document_id: string
  content: string
  similarity_score: number
  page_number: number | null
  metadata: Record<string, any>
}

const API_BASE = '/api/v1'

async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const errorData = await response.json().catch(() => ({ detail: response.statusText }))
    throw new Error(errorData.detail || `Request failed with status ${response.status}`)
  }
  const text = await response.text()
  if (!text) return undefined as T
  return JSON.parse(text)
}

export async function listDocuments(): Promise<{ documents: ApiDocument[]; total: number }> {
  const response = await fetch(`${API_BASE}/documents`)
  return handleResponse(response)
}

export async function uploadDocument(file: File): Promise<UploadResponse> {
  const formData = new FormData()
  formData.append('file', file)
  const response = await fetch(`${API_BASE}/upload`, {
    method: 'POST',
    body: formData,
  })
  return handleResponse(response)
}

export async function deleteDocument(documentId: string): Promise<void> {
  const response = await fetch(`${API_BASE}/documents/${documentId}`, {
    method: 'DELETE',
  })
  return handleResponse(response)
}

export async function getJobStatus(jobId: string): Promise<JobStatus> {
  const response = await fetch(`${API_BASE}/status/${jobId}`)
  return handleResponse(response)
}

export async function crawlUrl(url: string): Promise<CrawlResponse> {
  const response = await fetch(`${API_BASE}/crawl`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ url }),
  })
  return handleResponse(response)
}

export async function saveCrawledContent(
  markdownContent: string,
  title: string,
  sourceUrl: string
): Promise<UploadResponse> {
  const response = await fetch(`${API_BASE}/crawl/save`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      markdown_content: markdownContent,
      title,
      source_url: sourceUrl,
    }),
  })
  return handleResponse(response)
}

export async function searchDocuments(
  query: string,
  limit: number = 5
): Promise<{ query: string; results: SearchResult[]; total_results: number }> {
  const response = await fetch(
    `${API_BASE}/search?query=${encodeURIComponent(query)}&limit=${limit}`
  )
  return handleResponse(response)
}

export async function chunkAndEmbed(documentId: string): Promise<any> {
  const response = await fetch(`${API_BASE}/chunk-and-embed/${documentId}`, {
    method: 'POST',
  })
  return handleResponse(response)
}

export async function healthCheck(): Promise<any> {
  const response = await fetch(`${API_BASE}/health`)
  return handleResponse(response)
}
