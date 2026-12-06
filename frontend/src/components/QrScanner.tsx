import jsQR from 'jsqr'
import { useEffect, useRef, useState } from 'react'

function cameraProblem(err: unknown): string {
  const name = (err as { name?: string })?.name
  if (name === 'NotAllowedError') return 'Camera access was blocked. Allow the camera in your browser settings, or type the code instead.'
  if (name === 'NotFoundError' || name === 'OverconstrainedError') return "We couldn't find a camera on this device. Type the code instead."
  return "The camera couldn't start. Type the code instead."
}

const SCAN_EVERY_MS = 150
const MAX_SIDE = 800 // downscale big camera frames: faster, and jsQR reads them just as well

/**
 * Live QR scanning with the device camera, decoded with jsQR. Browsers allow the camera only on
 * HTTPS or localhost. Calls onResult once with the decoded text, then stops the camera.
 */
export default function QrScanner({ onResult }: { onResult: (text: string) => void }) {
  const videoRef = useRef<HTMLVideoElement>(null)
  const onResultRef = useRef(onResult)
  const secure = typeof navigator !== 'undefined' && !!navigator.mediaDevices?.getUserMedia
  const [error, setError] = useState<string | null>(
    secure ? null : 'Camera scanning needs a secure (HTTPS) connection. Type the code instead.',
  )

  useEffect(() => {
    onResultRef.current = onResult
  }, [onResult])

  useEffect(() => {
    const video = videoRef.current
    if (!secure || !video) return
    // Each run owns its own camera stream, so a quick unmount/remount (React StrictMode,
    // reopening the dialog) can never stop the stream of the newer run.
    let stopped = false
    let stream: MediaStream | undefined
    let timer: number | undefined
    const canvas = document.createElement('canvas')
    const ctx = canvas.getContext('2d', { willReadFrequently: true })

    const tick = () => {
      if (stopped || !ctx) return
      if (video.readyState >= video.HAVE_CURRENT_DATA && video.videoWidth) {
        const scale = Math.min(1, MAX_SIDE / Math.max(video.videoWidth, video.videoHeight))
        canvas.width = Math.round(video.videoWidth * scale)
        canvas.height = Math.round(video.videoHeight * scale)
        ctx.drawImage(video, 0, 0, canvas.width, canvas.height)
        const frame = ctx.getImageData(0, 0, canvas.width, canvas.height)
        const code = jsQR(frame.data, frame.width, frame.height, { inversionAttempts: 'dontInvert' })
        if (code?.data) {
          stopped = true
          stream?.getTracks().forEach((t) => t.stop())
          onResultRef.current(code.data)
          return
        }
      }
      timer = window.setTimeout(tick, SCAN_EVERY_MS)
    }

    navigator.mediaDevices
      .getUserMedia({ video: { facingMode: 'environment' }, audio: false })
      .then(async (s) => {
        if (stopped) {
          s.getTracks().forEach((t) => t.stop())
          return
        }
        stream = s
        video.srcObject = s
        await video.play().catch(() => undefined)
        tick()
      })
      .catch((err) => {
        if (!stopped) setError(cameraProblem(err))
      })

    return () => {
      stopped = true
      window.clearTimeout(timer)
      stream?.getTracks().forEach((t) => t.stop())
    }
  }, [secure])

  return (
    <div className="scanner">
      {error ? (
        <p className="scanner__error" role="alert">
          {error}
        </p>
      ) : (
        <>
          <video ref={videoRef} className="scanner__video" muted playsInline aria-label="Camera preview" />
          <p className="scanner__hint">Hold the QR code inside the frame.</p>
        </>
      )}
    </div>
  )
}
