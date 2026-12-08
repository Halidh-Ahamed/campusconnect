import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { Chips, ReportBlock, ScoreBadge, ScoreBreakdown, SkillInput } from './ui'

const score = {
  total: 72,
  components: { skill_coverage: 1, semantic_similarity: 0.4, interest_overlap: 0.5 },
  weights: { skill_coverage: 0.5, semantic_similarity: 0.3, interest_overlap: 0.2 },
  missing_skills: [], matched_interests: ['healthcare'], notes: ['Skill coverage scaled by 0.80 because the profile lists 10 skills.'],
}

describe('score display', () => {
  it('badge shows the total with an accessible label', () => {
    render(<ScoreBadge match={score} />)
    expect(screen.getByLabelText('72 percent fit')).toHaveTextContent('72% fit')
  })

  it('breakdown shows every component as a meter, plus notes', () => {
    render(<ScoreBreakdown score={score} />)
    expect(screen.getAllByRole('meter')).toHaveLength(3)
    expect(screen.getByRole('meter', { name: /missing skills/ })).toHaveAttribute('aria-valuenow', '100')
    expect(screen.getByText(/Shared interests: healthcare/)).toBeInTheDocument()
    expect(screen.getByText(/scaled by 0.80/)).toBeInTheDocument()
  })

  it('breakdown leaves out skill coverage when the team listed no skills', () => {
    const { skill_coverage: _, ...components } = score.components
    render(<ScoreBreakdown score={{ ...score, components }} />)
    expect(screen.getAllByRole('meter')).toHaveLength(2)
  })

  it('chips highlight matched skills case-insensitively', () => {
    render(<Chips items={['React', 'Go']} highlight={['react']} />)
    expect(screen.getByText('React')).toHaveClass('ok')
    expect(screen.getByText('Go')).not.toHaveClass('ok')
  })
})

describe('SkillInput', () => {
  it('adds on Enter, ignores duplicates, removes with the keyboard', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response('[]', { status: 200 }))
    const onChange = vi.fn()
    const { rerender } = render(<SkillInput value={['React']} onChange={onChange} />)
    const input = screen.getByRole('combobox')
    await userEvent.type(input, 'react{Enter}')
    expect(onChange).not.toHaveBeenCalled()             // duplicate, any case
    await userEvent.type(input, 'FastAPI{Enter}')
    expect(onChange).toHaveBeenLastCalledWith(['React', 'FastAPI'])
    rerender(<SkillInput value={['React', 'FastAPI']} onChange={onChange} />)
    screen.getByRole('button', { name: 'Remove React' }).focus()
    await userEvent.keyboard('{Enter}')
    expect(onChange).toHaveBeenLastCalledWith(['FastAPI'])
  })
})

describe('ReportBlock', () => {
  it('reports through an inline form (no window.prompt)', async () => {
    const prompt = vi.spyOn(window, 'prompt')
    const f = vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response('{"id":1}', { status: 201 }))
    render(<ReportBlock teamId={7} />)
    await userEvent.click(screen.getByRole('button', { name: 'Report' }))
    await userEvent.type(screen.getByLabelText('Reason for the report'), 'spam team')
    await userEvent.click(screen.getByRole('button', { name: 'Send report' }))
    expect(JSON.parse(f.mock.calls[0][1].body)).toEqual({ target_team_id: 7, reason: 'spam team' })
    expect(await screen.findByRole('status')).toHaveTextContent('moderator')
    expect(prompt).not.toHaveBeenCalled()
  })
})
