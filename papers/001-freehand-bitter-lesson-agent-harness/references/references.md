# References

## The paper
- Zeng, Z., Zhao, Y., Tian, M., Yang, Y., Dai, Q., Liu, B., Qiu, K., Zhuang, B., Zhu, J., Luo, C.
  *Freehand: The Bitter Lesson Comes to Agent Harnesses.* arXiv:2612.02442, 2026.
  Code: https://github.com/microsoft/FreeHand · Page: https://microsoft.github.io/FreeHand/

## Background the paper builds on
- Sutton, R. *The Bitter Lesson*, 2019. http://www.incompleteideas.net/IncIdeas/BitterLesson.html
- Yao, S. et al. *ReAct: Synergizing Reasoning and Acting in Language Models.* ICLR 2023. (the observe–reason–act loop)
- Yang, J. et al. *SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering.* NeurIPS 2024. (the case *for* specialised interfaces)
- Lieret, K., Yang, J. et al. *mini-SWE-agent.* https://github.com/SWE-agent/mini-swe-agent (bash-only baseline, fixed 30 s timeout)

## Closely related (from the paper's related work)
- Patel et al. *The Bitter Lesson of Tool Calling.* arXiv:2608.06370.
- Brilliantov et al. *How Much of a Harness Does a Strong Agent Need for Autonomous ML Engineering?* arXiv:2609.40303.
- Zhang et al. *Stop Comparing LLM Agents Without Disclosing the Harness.* arXiv:2605.23950.
- Li et al. *Finding the Right Fit: Model–Harness Interactions Across Agent Tasks.* arXiv:2610.00917.

## Platform documentation used in the implementation
- Claude Messages API: streaming, tool use, adaptive thinking, `output_config.effort`, prompt caching.
- Thinking-block binding (`thinking.block_binding.prefix_mismatch_behavior`, beta `thinking-binding-controls-2026-08-01`).
- Server-side refusal fallback (beta `server-side-fallback-2026-07-01`).

## Cross-check against the official implementation
_To do: record differences between our harness and `microsoft/FreeHand` here._
