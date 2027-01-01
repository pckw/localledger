import { ApiError } from '../../api/client'

export function ErrorMessage({ error }: { error: Error }) {
  const problems = error instanceof ApiError ? error.problems : []
  return (
    <div role="alert" className="notice notice--error">
      <p>{error.message}</p>
      {problems.length > 0 && (
        <ul>
          {problems.map((problem) => (
            <li key={problem}>{problem}</li>
          ))}
        </ul>
      )}
    </div>
  )
}
