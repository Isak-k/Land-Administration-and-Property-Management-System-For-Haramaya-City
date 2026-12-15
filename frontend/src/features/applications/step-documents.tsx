import { useId, useRef, useState } from "react";
import { FileText, Trash2, Upload } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Card,
  CardContent,
} from "@/components/ui/card";
import type { AttachedDocument } from "@/types/application";

interface StepDocumentsProps {
  documents: AttachedDocument[];
  onAdd: (doc: AttachedDocument) => void;
  onRemove: (localId: string) => void;
  onNext: () => void;
  onBack: () => void;
}

const MAX_FILE_SIZE_MB = 10;
const MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024;
const ALLOWED_TYPES = ["application/pdf", "image/jpeg", "image/png"];

/**
 * Step 4 — supporting documents.
 *
 * Applicants attach required original documents before physical verification
 * at the office. Files are held in browser memory only; they are never
 * uploaded anywhere until the agreed API endpoint exists. The UI makes this
 * explicit with a labeled notice.
 */
export function StepDocuments({
  documents,
  onAdd,
  onRemove,
  onNext,
  onBack,
}: StepDocumentsProps) {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const descriptionId = useId();
  const [description, setDescription] = useState("");
  const [fileError, setFileError] = useState("");
  const [descriptionError, setDescriptionError] = useState("");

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

    if (!description.trim()) {
      setDescriptionError("Please provide a description before attaching.");
      return;
    }
    setDescriptionError("");

    const doc: AttachedDocument = {
      localId: `${Date.now()}-${Math.random().toString(36).slice(2)}`,
      description: description.trim(),
      file,
    };
    onAdd(doc);
    setDescription("");
    e.target.value = "";
  }

  function handleAttachClick() {
    if (!description.trim()) {
      setDescriptionError("Please provide a description before attaching a file.");
      return;
    }
    setDescriptionError("");
    fileInputRef.current?.click();
  }

  return (
    <div className="flex flex-col gap-5" role="region" aria-label="Supporting documents">
      <div className="flex flex-col gap-1">
        <p className="text-sm text-muted-foreground">
          Attach copies of supporting documents. Online applicants must also
          bring the{" "}
          <strong>originals</strong> to the office for physical verification
          by a Registration Officer. Only PDF, JPEG, and PNG files are
          accepted (maximum {MAX_FILE_SIZE_MB} MB each).
        </p>
        <p
          className="rounded-md bg-secondary px-3 py-2 text-xs text-secondary-foreground"
          data-testid="documents-dev-notice"
        >
          <strong>Development notice:</strong> Files attached here are held in
          browser memory only and are not uploaded to any server. Document
          upload will use the agreed API endpoint once it is available.
        </p>
      </div>

      {/* Attach a document */}
      <Card>
        <CardContent className="flex flex-col gap-3 pt-4">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor={`${descriptionId}-desc`}>
              Document description
              <span className="ml-1 text-destructive" aria-hidden="true">
                *
              </span>
            </Label>
            <Input
              id={`${descriptionId}-desc`}
              placeholder="e.g. National ID – front"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              aria-invalid={!!descriptionError}
              aria-describedby={
                descriptionError ? `${descriptionId}-desc-err` : undefined
              }
            />
            {descriptionError && (
              <p
                id={`${descriptionId}-desc-err`}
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

      {/* Attached list */}
      {documents.length > 0 ? (
        <section aria-label="Attached documents" className="flex flex-col gap-2">
          <p className="text-sm font-medium">
            Attached documents ({documents.length})
          </p>
          <ul className="flex flex-col gap-2" role="list">
            {documents.map((doc) => (
              <li
                key={doc.localId}
                className="flex items-center justify-between gap-3 rounded-md border border-border bg-card p-3"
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
                    </p>
                  </div>
                </div>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  aria-label={`Remove ${doc.description}`}
                  onClick={() => onRemove(doc.localId)}
                >
                  <Trash2 className="size-4 text-destructive" aria-hidden="true" />
                </Button>
              </li>
            ))}
          </ul>
        </section>
      ) : (
        <p className="text-sm text-muted-foreground">
          No documents attached yet.
        </p>
      )}

      <div className="flex justify-between">
        <Button type="button" variant="outline" onClick={onBack}>
          Back
        </Button>
        <Button type="button" onClick={onNext}>
          Continue to review
        </Button>
      </div>
    </div>
  );
}
