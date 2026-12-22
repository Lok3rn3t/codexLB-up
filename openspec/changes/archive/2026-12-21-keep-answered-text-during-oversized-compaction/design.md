# Compact history selection

An individual message larger than the entire wire budget cannot survive
lossless selection. For an answered user message, replace only direct inline
image content parts and let the existing selector handle the resulting
history. Never run a string replacement over prompt text or file handles.
Use a separate compact payload so the original history remains available for
generation and the complete-resend check can still reject modified input.

An assistant reply later in the transcript distinguishes a historical message
from input awaiting a reply. A trigger alone is insufficient. Existing
required-state and tool-pair checks still apply. If text alone is too large,
normal selection and required-item errors still apply.
