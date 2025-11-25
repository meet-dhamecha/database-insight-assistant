# Quick Fix Script
# This will add JUST the Data Health button and functions to the existing file

import re

# Read current file
with open('templates/ingest/datastore_detail.html', 'r', encoding='utf-8', errors='ignore') as f:
    content = f.read()

# Check if we need to add the button
if 'show-health-btn' not in content:
    print("Adding Data Health button...")
    
    # Find where to add the button - look for where table rows are rendered
    # We'll add it in the renderTableRows function after the header is created
    
    # Pattern to find: after creating the header div and before appending pagination
    pattern = r'(const header = \$\(.*?\);.*?header\.append\(summary\);)'
    
    if re.search(pattern, content, re.DOTALL):
        # Add the button code after the summary
        button_code = '''
      
      // Data Health Button
      const healthButton = $('<button type="button" id="show-health-btn" class="rounded-lg bg-gradient-to-r from-rose-600 to-rose-500 px-4 py-2 text-sm font-bold text-white shadow-md transition-all hover:from-rose-500 hover:to-rose-400 hover:shadow-glow">🏥 Data Health</button>');
      healthButton.on('click', () => showHealthReport(tableName));
      header.append(healthButton);'''
        
        content = re.sub(
            r'(header\.append\(summary\);)',
            r'\1' + button_code,
            content,
            count=1
        )
        print("✅ Button code added")
    else:
        print("❌ Could not find insertion point for button")

# Add the health section HTML if not present
if 'health-section' not in content:
    print("Adding Data Health section HTML...")
    
    # Add before </main>
    health_html = '''
    <!-- Data Health Section -->
    <section id="health-section"
      class="mt-8 rounded-3xl border border-white/40 glass-effect p-8 shadow-2xl hover:shadow-glow transition-all dark:border-slate-700/50 hidden">
      <div class="space-y-6">
        <div class="flex items-center justify-between gap-4 border-b-2 border-slate-300/80 pb-4 dark:border-slate-700/80">
          <div class="flex items-center gap-3">
            <div class="flex h-10 w-10 items-center justify-center rounded-lg bg-gradient-to-br from-rose-400 to-rose-600 shadow-md">
              <svg class="h-6 w-6 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
              </svg>
            </div>
            <h3 class="text-2xl font-bold text-slate-900 dark:text-slate-100">Data Health Report</h3>
          </div>
          <button id="close-health-btn" type="button"
            class="rounded-lg border-2 border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-600 shadow-sm transition-all hover:border-red-500 hover:bg-red-50 hover:text-red-600 hover:shadow-md dark:border-slate-700 dark:bg-slate-900/60 dark:text-slate-300 dark:hover:border-red-500 dark:hover:bg-red-500/10 dark:hover:text-red-400">
            ✕ Close
          </button>
        </div>

        <div class="grid grid-cols-1 gap-8 lg:grid-cols-3">
            <div class="rounded-2xl bg-white/50 p-6 shadow-sm dark:bg-slate-800/50 flex flex-col items-center justify-center text-center">
                <div class="relative flex items-center justify-center">
                    <svg class="h-32 w-32 transform -rotate-90">
                        <circle cx="64" cy="64" r="56" stroke="currentColor" stroke-width="12" fill="transparent" class="text-slate-200 dark:text-slate-700" />
                        <circle id="health-score-circle" cx="64" cy="64" r="56" stroke="currentColor" stroke-width="12" fill="transparent" stroke-dasharray="351.86" stroke-dashoffset="351.86" class="text-emerald-500 transition-all duration-1000 ease-out" />
                    </svg>
                    <div class="absolute inset-0 flex items-center justify-center flex-col">
                        <span id="health-score-value" class="text-4xl font-bold text-slate-900 dark:text-slate-100">0</span>
                        <span class="text-xs font-medium text-slate-500 uppercase">Score</span>
                    </div>
                </div>
                <h4 class="mt-4 text-lg font-bold text-slate-800 dark:text-slate-200">Overall Quality</h4>
                <p id="health-score-text" class="text-sm text-slate-500 dark:text-slate-400 mt-1">Calculating...</p>
            </div>

            <div class="lg:col-span-2 space-y-4">
                <h4 class="text-lg font-bold text-slate-800 dark:text-slate-200">Identified Issues</h4>
                <div id="health-issues-list" class="space-y-3 max-h-[300px] overflow-y-auto pr-2"></div>
            </div>
        </div>

        <div class="mt-6">
            <h4 class="text-lg font-bold text-slate-800 dark:text-slate-200 mb-4">Missing Values by Column</h4>
            <div class="h-[300px] w-full">
                <canvas id="missing-values-chart"></canvas>
            </div>
        </div>
      </div>
    </section>

  '''
    
    content = content.replace('</main>', health_html + '</main>')
    print("✅ Health section HTML added")

# Add JavaScript functions if not present
if 'showHealthReport' not in content:
    print("Adding JavaScript functions...")
    
    health_js = '''
    // Data Health Functions
    let healthChart = null;

    function showHealthReport(tableName) {
      const profile = tableProfiles.get(tableName);
      if (!profile || !profile.quality_report) {
        alert('No health report available for this table.');
        return;
      }

      const report = profile.quality_report;
      const score = profile.quality_score || 0;
      const section = document.getElementById('health-section');
      const circle = document.getElementById('health-score-circle');
      const valueEl = document.getElementById('health-score-value');
      const textEl = document.getElementById('health-score-text');

      const circumference = 2 * Math.PI * 56;
      const offset = circumference - (score / 100) * circumference;
      circle.style.strokeDashoffset = circumference;
      setTimeout(() => { circle.style.strokeDashoffset = offset; }, 100);

      if (score >= 90) {
        circle.classList.remove('text-yellow-500', 'text-red-500');
        circle.classList.add('text-emerald-500');
        textEl.textContent = "Excellent data quality";
      } else if (score >= 70) {
        circle.classList.remove('text-emerald-500', 'text-red-500');
        circle.classList.add('text-yellow-500');
        textEl.textContent = "Good, but needs attention";
      } else {
        circle.classList.remove('text-emerald-500', 'text-yellow-500');
        circle.classList.add('text-red-500');
        textEl.textContent = "Poor data quality";
      }

      $({ val: 0 }).animate({ val: score }, {
        duration: 1000,
        step: function() { valueEl.textContent = Math.floor(this.val); }
      });

      const issuesList = $('#health-issues-list');
      issuesList.empty();
      const issues = report.quality?.issues || [];
      
      if (issues.length === 0) {
        issuesList.append('<div class="flex items-center gap-3 rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-emerald-800 dark:border-emerald-800 dark:bg-emerald-900/30 dark:text-emerald-200"><svg class="h-5 w-5 flex-shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7" /></svg><span class="font-medium">No major issues detected!</span></div>');
      } else {
        issues.forEach(issue => {
          issuesList.append(`<div class="flex items-start gap-3 rounded-lg border border-rose-200 bg-rose-50 p-3 text-rose-800 dark:border-rose-800 dark:bg-rose-900/30 dark:text-rose-200"><svg class="h-5 w-5 flex-shrink-0 mt-0.5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" /></svg><span>${issue}</span></div>`);
        });
      }

      if (healthChart) healthChart.destroy();
      const colStats = report.stats?.columns_stats || {};
      const labels = Object.keys(colStats);
      const missingData = labels.map(col => colStats[col].missing_pct || 0);
      const ctx = document.getElementById('missing-values-chart').getContext('2d');
      const isDark = document.documentElement.classList.contains('dark');

      healthChart = new Chart(ctx, {
        type: 'bar',
        data: {
          labels: labels,
          datasets: [{
            label: 'Missing Values (%)',
            data: missingData,
            backgroundColor: 'rgba(244, 63, 94, 0.6)',
            borderColor: 'rgba(244, 63, 94, 1)',
            borderWidth: 1
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { display: false },
            tooltip: { callbacks: { label: (context) => `${context.raw}% Missing` } }
          },
          scales: {
            y: {
              beginAtZero: true,
              max: 100,
              grid: { color: isDark ? 'rgba(255,255,255,0.1)' : 'rgba(0,0,0,0.1)' },
              ticks: { color: isDark ? '#cbd5e1' : '#475569' }
            },
            x: {
              grid: { display: false },
              ticks: { color: isDark ? '#cbd5e1' : '#475569' }
            }
          }
        }
      });

      section.classList.remove('hidden');
      section.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }

    $(document).on('click', '#close-health-btn', function() {
      $('#health-section').addClass('hidden');
    });

'''
    
    # Find the last </script> tag before </body>
    body_pos = content.rfind('</body>')
    script_pos = content.rfind('</script>', 0, body_pos)
    
    if script_pos != -1:
        content = content[:script_pos] + health_js + content[script_pos:]
        print("✅ JavaScript functions added")
    else:
        print("❌ Could not find </script> tag")

# Write the updated file
with open('templates/ingest/datastore_detail.html', 'w', encoding='utf-8') as f:
    f.write(content)

print("\n🎉 File updated successfully!")
print("📁 Location: templates/ingest/datastore_detail.html")
print("\n🔄 Next steps:")
print("1. Refresh your browser (Ctrl+F5)")
print("2. Upload test_data_quality.csv")
print("3. Click on the datastore")
print("4. Select a table")
print("5. Look for the '🏥 Data Health' button!")
