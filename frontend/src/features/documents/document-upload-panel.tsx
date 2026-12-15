import { useId, useRef, useState } from "react";
import { FileText, Trash2, Upload } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent } from "@/components/ui/card";
import type { AttachedDocument } from "@/types/application";
import type { ApplicationDocumentItem } from "@/types/application-api";

const MAX_FILE_SIZE_MB = 10;
const MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024;
const ALLOWED_TYPES = ["application/pdf", "image/jpeg", "image/png"];

interface DocumentUploadPanelProps {
  /** Already-confirmed documents returned from the backend (read-only). */
  confirmedDocuments?: ApplicationDocumentItem[];
  /** Staged in-browser documents awaiting submission. */
  stagedDocuments: AttachedDocument[];
  onAdd: (doc: AttachedDocument) => void;
  onRemove: (localId: string) => void;
  /** True while backend upload is in progress. */
  uploading?: boolean;
}

/**
 * Reusable document upload panel.
 *
 * Shows already-confirmed backend documents (read-only), staged in-memory
 * documents (removable), and an attach control. Files are held in browser
 * memory only until a real upload endpoint exists; a persistent notice
 * makes this explicit.
 *
 * Security rules:
 * - Never generates URLs from private storage paths.
 * - Never stores documents in localStorage.
 * - Backend documents are shown by name only; download requires an
 *   authorized backend endpoint (not yet available).
 */
export function DocumentUploadPanel({
  confirmedDocuments = [],
  stagedDocuments,
  onAdd,
  onRemove,
  uploading = false,
}: DocumentUploadPanelProps) {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const baseId = useId();
  const [description, setDescription] = useState("");
  const [fileError, setFileError] = useState("");
  const [descriptionError, setDescriptionError] = useState("");

  function handleAttachClick() {
    if (!description.trim()) {
      setDescriptionError("Please provide a description before attaching a file.");
      return;
    }
    setDescriptionError("");
    fileInputRef.current?.click();
  }

  function handleFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    setFileError("");
    const file = e.target.files?.[0];
    if (!file) return;

    if (!ALLOWED_TYPES.includes(file.type)) {
      setFileError("Only PDF, JPEG, and PNG files are accepted.");
      e.target.value = "";
      return;
    }
    if (file.size > MAX_FILE_SIZE_BYTES) {
      setFileError(`File must be ${MAX_FILE_SIZE_MB} MB or smaller.`);
      e.target.value = "";
      return;
    }

    const doc: AttachedDocument = {
      localId: `${Date.now()}-${Math.random().toString(36).slice(2)}`,
      description: description.trim(),
      file,
    };
    onAdd(doc);
    setDescription("");
    e.target.value = "";
  }

  return (
    <div className="flex flex-col gap-4">
      {/* Upload-endpoint notice */}
      <p
        className="rounded-md bg-secondary px-3 py-2 text-xs text-secondary-foreground"
        data-testid="upload-dev-notice"
      >
        <strong>Development notice:</strong> Files attached here are held in
        browser memory only. Upload to the backend will use the agreed
        multipart API endpoint once it is available. Documents stored on the
        backend are listed by name only — download requires an authorized
        endpoint.
      </p>

      {/* Backend-confirmed documents (read-only) */}
      {confirmedDocuments.length > 0 && (
        <section aria-label="Confirmed documents" className="flex flex-col gap-1.5">
          <p className="text-sm font-semibold">Submitted documents</p>
          <ul className="flex flex-col gap-1.5" role="list">
            {confirmedDocuments.map((doc) => (
              <li
                key={doc.id}
                className="flex items-start gap-3 rounded-md border border-border p-2.5"
              >
                <FileText
                  className="mt-0.5 size-4 shrink-0 text-muted-foreground"
                  aria-hidden="true"
                />
                <div className="flex min-w-0 flex-col gap-0.5">
                  <p className="truncate text-sm font-medium">{doc.title}</p>
                  <p className="truncate text-xs text-muted-foreground">
                    {doc.original_filename}
                    {doc.size_bytes != null &&
                      ` — ${(doc.size_bytes / 1024).toFixed(0)} KB`}
                  </p>
                  {doc.requirement_name && (
                    <p className="text-xs text-muted-foreground">
                      Requirement: {doc.requirement_name}
                    </p>
                  )}
                  <p className="text-xs text-muted-foreground">
                    Download not available — requires an authorized backend endpoint.
                  </p>
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}

      {/* Staged documents */}
      {stagedDocuments.length > 0 && (
        <section aria-label="Staged documents" className="flex flex-col gap-1.5">
          <p className="text-sm font-semibold">
            Staged documents ({stagedDocuments.length})
          </p>
          <ul className="flex flex-col gap-1.5" role="list">
            {stagedDocuments.map((doc) => (
              <li
                key={doc.localId}
                className="flex items-center justify-between gap-3 rounded-md border border-dashed border-warning/50 bg-warning/5 p-2.5"
              >
                <div className="flex min-w-0 items-center gap-3">
                  <FileText
                    className="size-4 shrink-0 text-muted-foreground"
                    aria-hidden="true"
                  />
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium">
                      {doc.description}
                    </p>
                    <p className="truncate text-xs text-muted-foreground">
                      {doc.file.name} —{" "}
                      {(doc.file.size / 1024).toFixed(0)} KB
                      <span className="ml-2 text-warning font-medium">
                        (staged, not uploaded)
                      </span>
                    </p>
                  </div>
                </div>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  aria-label={`Remove staged document: ${doc.description}`}
                  disabled={uploading}
                  onClick={() => onRemove(doc.localId)}
                >
                  <Trash2 className="size-4 text-destructive" aria-hidden="true" />
                </Button>
              </li>
            ))}
          </ul>
        </section>
      )}

      {/* Attach new document */}
      <Card>
        <CardContent className="flex flex-col gap-3 pt-4">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor={`${baseId}-desc`}>
              Document description
              <span className="ml-1 text-destructive" aria-hidden="true">*</span>
            </Label>
            <Input
              id={`${baseId}-desc`}
              placeholder="e.g. National ID – front"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              aria-invalid={!!descriptionError}
              aria-describedby={
                descriptionError ? `${baseId}-desc-err` : undefined
              }
            />
            {descriptionError && (
              <p
                id={`${baseId}-desc-err`}
                role="alert"
                className="text-xs text-destructive"
              >
                {descriptionError}
              </p>
            )}
          </div>

          <div className="flex flex-col gap-1">
            <input
              ref={fileInputRef}
              type="file"
              accept={ALLOWED_TYPES.join(",")}
              className="sr-only"
              aria-label="Choose file"
              onChange={handleFileChange}
              tabIndex={-1}
            />
            <Button
              type="button"
              variant="outline"
              className="self-start"
              disabled={uploading}
              onClick={handleAttachClick}
            >
              <Upload className="size-4" aria-hidden="true" />
              Attach file
            </Button>
            {fileError && (
              <p role="alert" className="text-xs text-destructive">
                {fileError}
              </p>
            )}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
