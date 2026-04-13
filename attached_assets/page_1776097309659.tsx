"use client"

import { useState } from "react"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { DocumentUpload } from "@/components/document-upload"
import { UrlCrawler } from "@/components/url-crawler"
import { DocumentList } from "@/components/document-list"
import { FileText, Globe, Database } from "lucide-react"

export default function RAGManager() {
  const [documents, setDocuments] = useState<
    Array<{
      id: string
      title: string
      tags: string[]
      type: "document" | "url"
      source: string
      createdAt: Date
      status: "processing" | "completed" | "failed"
    }>
  >([
    {
      id: "1",
      title: "Product Documentation",
      tags: ["docs", "product"],
      type: "document",
      source: "product-docs.pdf",
      createdAt: new Date("2024-01-15"),
      status: "completed",
    },
    {
      id: "2",
      title: "API Reference",
      tags: ["api", "technical"],
      type: "url",
      source: "https://docs.example.com/api",
      createdAt: new Date("2024-01-14"),
      status: "completed",
    },
    {
      id: "3",
      title: "User Guide",
      tags: ["guide", "onboarding"],
      type: "document",
      source: "user-guide.docx",
      createdAt: new Date("2024-01-13"),
      status: "processing",
    },
  ])

  const handleDocumentUpload = (doc: {
    title: string
    tags: string[]
    fileName: string
  }) => {
    const newDoc = {
      id: Date.now().toString(),
      title: doc.title,
      tags: doc.tags,
      type: "document" as const,
      source: doc.fileName,
      createdAt: new Date(),
      status: "processing" as const,
    }
    setDocuments((prev) => [newDoc, ...prev])

    // Simulate processing
    setTimeout(() => {
      setDocuments((prev) =>
        prev.map((d) =>
          d.id === newDoc.id ? { ...d, status: "completed" as const } : d
        )
      )
    }, 3000)
  }

  const handleUrlsCrawl = (urls: Array<{ url: string; title: string }>) => {
    const newDocs = urls.map((item) => ({
      id: Date.now().toString() + Math.random(),
      title: item.title,
      tags: ["web", "crawled"],
      type: "url" as const,
      source: item.url,
      createdAt: new Date(),
      status: "processing" as const,
    }))
    setDocuments((prev) => [...newDocs, ...prev])

    // Simulate processing
    newDocs.forEach((doc, index) => {
      setTimeout(() => {
        setDocuments((prev) =>
          prev.map((d) =>
            d.id === doc.id ? { ...d, status: "completed" as const } : d
          )
        )
      }, 2000 + index * 1000)
    })
  }

  const handleDeleteDocument = (id: string) => {
    setDocuments((prev) => prev.filter((d) => d.id !== id))
  }

  return (
    <div className="min-h-screen">
      {/* Header */}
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

      {/* Main Content */}
      <main className="container mx-auto px-6 py-8">
        <div className="grid gap-8 lg:grid-cols-[1fr,400px]">
          {/* Left Column - Document List */}
          <div className="order-2 lg:order-1">
            <DocumentList
              documents={documents}
              onDelete={handleDeleteDocument}
            />
          </div>

          {/* Right Column - Upload/Crawl */}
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
                  <DocumentUpload onUpload={handleDocumentUpload} />
                </TabsContent>

                <TabsContent value="crawl" className="mt-4">
                  <UrlCrawler onCrawl={handleUrlsCrawl} />
                </TabsContent>
              </Tabs>
            </div>
          </div>
        </div>
      </main>
    </div>
  )
}
