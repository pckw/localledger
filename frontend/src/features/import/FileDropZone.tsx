import { useId, useState, type DragEvent } from 'react'

interface FileDropZoneProps {
  disabled: boolean
  onFiles: (files: File[]) => void
  /** Only one file (the first one if several are dropped). */
  single?: boolean
}

function csvFiles(list: FileList | null): File[] {
  return Array.from(list ?? [])
}

/** File chooser for CSV exports, with drag & drop. */
export function FileDropZone({ disabled, onFiles, single = false }: FileDropZoneProps) {
  const inputId = useId()
  const [dragging, setDragging] = useState(false)

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault()
    setDragging(false)
    const files = csvFiles(event.dataTransfer.files)
    if (!disabled && files.length > 0) {
      onFiles(files)
    }
  }

  return (
    <div
      className={`dropzone${dragging ? ' dropzone--active' : ''}`}
      onDragOver={(event) => {
        event.preventDefault()
        setDragging(true)
      }}
      onDragLeave={() => {
        setDragging(false)
      }}
      onDrop={handleDrop}
    >
      <p>{single ? 'CSV-Export' : 'CSV-Exporte'} hierher ziehen oder</p>
      <label htmlFor={inputId} className="button">
        {single ? 'Datei auswählen …' : 'Dateien auswählen …'}
      </label>
      <input
        id={inputId}
        className="visually-hidden"
        type="file"
        accept=".csv,text/csv"
        multiple={!single}
        disabled={disabled}
        onChange={(event) => {
          const files = csvFiles(event.target.files)
          // Allow choosing the same files again later.
          event.target.value = ''
          if (files.length > 0) {
            onFiles(files)
          }
        }}
      />
      {!single && (
        <p className="hint">
          Mehrere Dateien auf einmal sind möglich, z. B. ein Export je Quartal. Überlappende
          Zeiträume sind kein Problem, doppelte Umsätze werden erkannt.
        </p>
      )}
    </div>
  )
}
