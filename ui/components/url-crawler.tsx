"use client"

import { useState } from "react"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Globe, Plus, Trash2, ArrowRight, Link, Loader2 } from "lucide-react"

interface UrlItem {
  id: string
  url: string
  title: string
}

interface UrlCrawlerProps {
  onCrawl: (urls: Array<{ url: string; title: string }>) => void
  isCrawling: boolean
}

export function UrlCrawler({ onCrawl, isCrawling }: UrlCrawlerProps) {
  const [urls, setUrls] = useState<UrlItem[]>([
    { id: "1", url: "", title: "" },
  ])

  const addUrl = () => {
    setUrls([...urls, { id: Date.now().toString(), url: "", title: "" }])
  }

  const removeUrl = (id: string) => {
    if (urls.length > 1) {
      setUrls(urls.filter((u) => u.id !== id))
    }
  }

  const updateUrl = (id: string, field: "url" | "title", value: string) => {
    setUrls(urls.map((u) => (u.id === id ? { ...u, [field]: value } : u)))
  }

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    const validUrls = urls.filter((u) => u.url.trim())
    if (validUrls.length === 0) return

    onCrawl(
      validUrls.map((u) => ({
        url: u.url,
        title: u.title || (() => { try { return new URL(u.url).hostname } catch { return u.url } })(),
      }))
    )

    setUrls([{ id: Date.now().toString(), url: "", title: "" }])
  }

  const isValidUrl = (url: string) => {
    if (!url) return true
    try {
      new URL(url)
      return true
    } catch {
      return false
    }
  }

  const validUrlCount = urls.filter((u) => u.url.trim() && isValidUrl(u.url)).length

  return (
    <Card className="border-border bg-card">
      <CardHeader className="pb-4">
        <CardTitle className="text-base font-medium text-foreground">
          Crawl URLs
        </CardTitle>
        <p className="text-sm text-muted-foreground">
          Enter one or more URLs to crawl and add their content to your
          knowledge base
        </p>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-3">
            {urls.map((item, index) => (
              <div
                key={item.id}
                className="group rounded-lg border border-border bg-secondary/30 p-4 transition-colors hover:border-muted-foreground/50"
              >
                <div className="mb-3 flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <div className="flex h-6 w-6 items-center justify-center rounded bg-primary/10">
                      <Link className="h-3.5 w-3.5 text-primary" />
                    </div>
                    <span className="text-xs font-medium text-muted-foreground">
                      URL {index + 1}
                    </span>
                  </div>
                  {urls.length > 1 && (
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon"
                      className="h-7 w-7 opacity-0 transition-opacity group-hover:opacity-100"
                      onClick={() => removeUrl(item.id)}
                    >
                      <Trash2 className="h-4 w-4 text-muted-foreground hover:text-destructive" />
                    </Button>
                  )}
                </div>

                <div className="space-y-3">
                  <div>
                    <label
                      htmlFor={`url-${item.id}`}
                      className="mb-1 block text-xs text-muted-foreground"
                    >
                      URL
                    </label>
                    <Input
                      id={`url-${item.id}`}
                      type="url"
                      placeholder="https://example.com/page"
                      value={item.url}
                      onChange={(e) => updateUrl(item.id, "url", e.target.value)}
                      className={`bg-input ${
                        item.url && !isValidUrl(item.url)
                          ? "border-destructive focus-visible:ring-destructive"
                          : ""
                      }`}
                    />
                    {item.url && !isValidUrl(item.url) && (
                      <p className="mt-1 text-xs text-destructive">
                        Please enter a valid URL
                      </p>
                    )}
                  </div>
                  <div>
                    <label
                      htmlFor={`title-${item.id}`}
                      className="mb-1 block text-xs text-muted-foreground"
                    >
                      Title{" "}
                      <span className="text-muted-foreground/60">(optional)</span>
                    </label>
                    <Input
                      id={`title-${item.id}`}
                      placeholder="Custom title for this URL"
                      value={item.title}
                      onChange={(e) =>
                        updateUrl(item.id, "title", e.target.value)
                      }
                      className="bg-input"
                    />
                  </div>
                </div>
              </div>
            ))}
          </div>

          <Button
            type="button"
            variant="outline"
            className="w-full border-dashed border-border hover:border-muted-foreground hover:bg-secondary/50"
            onClick={addUrl}
          >
            <Plus className="mr-2 h-4 w-4" />
            Add Another URL
          </Button>

          <Button type="submit" className="w-full" disabled={validUrlCount === 0 || isCrawling}>
            {isCrawling ? (
              <>
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                Crawling...
              </>
            ) : (
              <>
                <Globe className="mr-2 h-4 w-4" />
                Crawl {validUrlCount > 0 && `${validUrlCount} `}URL
                {validUrlCount !== 1 ? "s" : ""}
                <ArrowRight className="ml-2 h-4 w-4" />
              </>
            )}
          </Button>
        </form>
      </CardContent>
    </Card>
  )
}
