"use client"

import { useState, useEffect, useCallback } from "react"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { DocumentUpload } from "@/components/document-upload"
import { UrlCrawler } from "@/components/url-crawler"
import { DocumentList } from "@/components/document-list"
import { FileText, Globe, Database } from "lucide-react"
import {
  listDocuments,
  uploadDocument,
  deleteDocument,
  crawlUrl,
  saveCrawledContent,
  chunkAndEmbed,
  type ApiDocument,
} from "@/lib/api"

interface UIDocument {
  id: string
  title: string
  type: "document" | "url"
  source: string
  fileType: string
  fileSize: number
  createdAt: Date
  status: "processing" | "completed" | "failed" | "queued"
}

function apiDocToUIDoc(doc: ApiDocument): UIDocument {
  const isUrl = doc.file_type === "md" && doc.original_filename.endsWith(".md")
  return {
    id: doc.id,
    title: doc.original_filename.replace(/\.[^/.]+$/, "").replace(/[-_]/g, " "),
    type: isUrl ? "url" : "document",
    source: doc.original_filename,
    fileType: doc.file_type,
    fileSize: doc.file_size_bytes,
    createdAt: doc.created_at ? new Date(doc.created_at) : new Date(),
    status: (doc.status as UIDocument["status"]) || "completed",
  }
}

export default function RAGManager() {
  const [documents, setDocuments] = useState<UIDocument[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [isUploading, setIsUploading] = useState(false)
  const [isCrawling, setIsCrawling] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [successMessage, setSuccessMessage] = useState<string | null>(null)

  const fetchDocuments = useCallback(async () => {
    try {
      const data = await listDocuments()
      setDocuments(data.documents.map(apiDocToUIDoc))
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load documents")
    } finally {
      setIsLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchDocuments()
    const interval = setInterval(fetchDocuments, 10000)
    return () => clearInterval(interval)
  }, [fetchDocuments])

  const showSuccess = (msg: string) => {
    setSuccessMessage(msg)
    setTimeout(() => setSuccessMessage(null), 4000)
  }

  const handleDocumentUpload = async (file: File) => {
    setIsUploading(true)
    setError(null)
    try {
      const response = await uploadDocument(file)
      showSuccess(`Document uploaded successfully. Processing started.`)
      await fetchDocuments()
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed")
    } finally {
      setIsUploading(false)
    }
  }

  const handleUrlsCrawl = async (
    urls: Array<{ url: string; title: string }>
  ) => {
    setIsCrawling(true)
    setError(null)
    try {
      const results = await Promise.allSettled(
        urls.map(async (item) => {
          const crawlResult = await crawlUrl(item.url)
          if (crawlResult.success && crawlResult.markdown) {
            await saveCrawledContent(
              crawlResult.markdown,
              item.title || crawlResult.title || item.url,
              item.url
            )
            return item.url
          } else {
            throw new Error(crawlResult.error || `Failed to crawl ${item.url}`)
          }
        })
      )
      const succeeded = results.filter((r) => r.status === "fulfilled").length
      const failed = results.filter((r) => r.status === "rejected")
      if (failed.length > 0 && succeeded > 0) {
        setError(`${failed.length} URL${failed.length !== 1 ? "s" : ""} failed to crawl`)
        showSuccess(`Successfully crawled ${succeeded} URL${succeeded !== 1 ? "s" : ""}`)
      } else if (failed.length > 0) {
        const reason = (failed[0] as PromiseRejectedResult).reason
        setError(reason instanceof Error ? reason.message : "All URLs failed to crawl")
      } else {
        showSuccess(`Successfully crawled ${succeeded} URL${succeeded !== 1 ? "s" : ""}`)
      }
      await fetchDocuments()
    } catch (err) {
      setError(err instanceof Error ? err.message : "Crawl failed")
    } finally {
      setIsCrawling(false)
    }
  }

  const handleDeleteDocument = async (id: string) => {
    setError(null)
    try {
      await deleteDocument(id)
      setDocuments((prev) => prev.filter((d) => d.id !== id))
      showSuccess("Document deleted successfully")
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed")
    }
  }

  const handleChunkAndEmbed = async (id: string) => {
    setError(null)
    try {
      const result = await chunkAndEmbed(id)
      showSuccess(result.message || "Chunking and embedding completed")
    } catch (err) {
      setError(err instanceof Error ? err.message : "Chunk & embed failed")
    }
  }

  return (
    <div className="min-h-screen">
      <header className="border-b border-border">
        <div className="container mx-auto px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary/10">
              <Database className="h-5 w-5 text-primary" />
            </div>
            <div>
              <h1 className="text-lg font-semibold text-foreground">
                RAG Manager
              </h1>
              <p className="text-sm text-muted-foreground">
                Manage your knowledge base
              </p>
            </div>
          </div>
        </div>
      </header>

      <main className="container mx-auto px-6 py-8">
        {error && (
          <div className="mb-6 rounded-lg border border-destructive/50 bg-destructive/10 p-4 text-sm text-destructive">
            {error}
            <button
              onClick={() => setError(null)}
              className="ml-2 font-medium underline"
            >
              Dismiss
            </button>
          </div>
        )}

        {successMessage && (
          <div className="mb-6 rounded-lg border border-primary/50 bg-primary/10 p-4 text-sm text-primary">
            {successMessage}
          </div>
        )}

        <div className="grid gap-8 lg:grid-cols-[1fr,400px]">
          <div className="order-2 lg:order-1">
            {isLoading ? (
              <div className="flex items-center justify-center py-20">
                <div className="flex flex-col items-center gap-3">
                  <div className="h-8 w-8 animate-spin rounded-full border-2 border-primary border-t-transparent" />
                  <p className="text-sm text-muted-foreground">Loading documents...</p>
                </div>
              </div>
            ) : (
              <DocumentList
                documents={documents}
                onDelete={handleDeleteDocument}
                onChunkAndEmbed={handleChunkAndEmbed}
              />
            )}
          </div>

          <div className="order-1 lg:order-2">
            <div className="sticky top-8">
              <Tabs defaultValue="upload" className="w-full">
                <TabsList className="grid w-full grid-cols-2 bg-secondary">
                  <TabsTrigger
                    value="upload"
                    className="flex items-center gap-2 data-[state=active]:bg-card"
                  >
                    <FileText className="h-4 w-4" />
                    Upload
                  </TabsTrigger>
                  <TabsTrigger
                    value="crawl"
                    className="flex items-center gap-2 data-[state=active]:bg-card"
                  >
                    <Globe className="h-4 w-4" />
                    Crawl URLs
                  </TabsTrigger>
                </TabsList>

                <TabsContent value="upload" className="mt-4">
                  <DocumentUpload
                    onUpload={handleDocumentUpload}
                    isUploading={isUploading}
                  />
                </TabsContent>

                <TabsContent value="crawl" className="mt-4">
                  <UrlCrawler
                    onCrawl={handleUrlsCrawl}
                    isCrawling={isCrawling}
                  />
                </TabsContent>
              </Tabs>
            </div>
          </div>
        </div>
      </main>
    </div>
  )
}
