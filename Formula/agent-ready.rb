class AgentReady < Formula
  desc "Local checks and independent review for agent-assisted projects"
  homepage "https://github.com/reuben-roy/agent-ready"
  head "https://github.com/reuben-roy/agent-ready.git", branch: "main"
  license "MIT"

  depends_on "python@3.13"

  def install
    libexec.install "bin", "ci", "kit", "templates", "presets", "docs", "references", "SKILL.md", "PROMPT.md"
    (bin/"agent-ready").write_env_script libexec/"bin/agent-ready", PATH: "#{Formula["python@3.13"].opt_libexec}/bin:$PATH"
  end

  test do
    assert_match "hooks:git", shell_output("#{bin}/agent-ready list")
  end
end
