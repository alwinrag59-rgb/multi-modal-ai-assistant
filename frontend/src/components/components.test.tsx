import { describe, it, expect, vi } from 'vitest';
import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { MessageBubble } from './MessageBubble';
import { TypingIndicator } from './TypingIndicator';
import { WorkflowViewer } from './WorkflowViewer';
import { ValidationPanel } from './ValidationPanel';

describe('Frontend Component & Accessibility Unit Tests', () => {
  
  it('renders MessageBubble correctly with user role and content', () => {
    const msg = {
      id: 'm1',
      role: 'user' as const,
      content: 'Hello, this is a test query',
      token_count: 5
    };

    render(<MessageBubble msg={msg} />);
    
    // Verify role label is rendered
    expect(screen.getByText('user')).toBeDefined();
    // Verify message text is rendered
    expect(screen.getByText('Hello, this is a test query')).toBeDefined();
  });

  it('renders MessageBubble entity tags list', () => {
    const msg = {
      id: 'm2',
      role: 'assistant' as const,
      content: 'Found user profile metrics.',
      token_count: 10,
      entities: [
        { id: 'e1', entity_name: 'Alpha Project', entity_type: 'Project' }
      ]
    };

    render(<MessageBubble msg={msg} />);
    expect(screen.getByText('🏷️ Alpha Project (Project)')).toBeDefined();
  });

  it('renders TypingIndicator with active animation dots', () => {
    render(<TypingIndicator />);
    expect(screen.getByText('AI')).toBeDefined();
  });

  it('renders WorkflowViewer modal timing metrics when open', () => {
    const result = {
      decision: 'DIRECT_RESPONSE' as const,
      pipeline: ['memory', 'validation'],
      trace_id: 't1',
      status: 'completed',
      timing: {
        total_duration_ms: 120.5,
        db_latency_ms: 30.2,
        model_latency_ms: 50.1
      },
      steps: [
        { step_name: 'memory', status: 'completed' as const, duration_ms: 10.5 }
      ],
      logs: [
        { rule_triggered: 'rule_direct', log_message: 'Passed check' }
      ]
    };

    render(
      <WorkflowViewer
        isOpen={true}
        onClose={() => {}}
        result={result}
      />
    );

    // Verify decision header
    expect(screen.getByText('DIRECT RESPONSE')).toBeDefined();
    // Verify timing metrics
    expect(screen.getByText('120.5 ms')).toBeDefined();
    expect(screen.getByText('30.2 ms')).toBeDefined();
    expect(screen.getByText('50.1 ms')).toBeDefined();
  });

  it('renders ValidationPanel decision status when open', () => {
    const result = {
      status: 'VALID' as const,
      overall_confidence: 0.95,
      validated_claims: [
        { claim_text: 'Alpha system online', is_supported: true, confidence: 0.95 }
      ],
      unsupported_claims: [],
      citations: [
        { source_type: 'doc', source_id: 'd1', citation_text: 'Ref 1' }
      ],
      warnings: [],
      trace_id: 'v1'
    };

    render(
      <ValidationPanel
        isOpen={true}
        onClose={() => {}}
        result={result}
      />
    );

    // Verify validation status badge
    expect(screen.getByText('✓ VALID (Fully Supported)')).toBeDefined();
    // Verify validated claim
    expect(screen.getByText('Alpha system online')).toBeDefined();
  });
});
