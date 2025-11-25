"""Add showHealthReport function to datastore_detail.html"""

# Read the file
with open('templates/ingest/datastore_detail.html', 'r', encoding='utf-8') as f:
    content = f.read()

# Check if function already exists
if 'function showHealthReport' in content:
    print("✅ showHealthReport function already exists!")
else:
    print("Adding showHealthReport function...")
    
    # The JavaScript code to add
    health_js = '''
    // ========== DATA HEALTH FUNCTIONS ==========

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

      // Update Score
      const circle = document.getElementById('health-score-circle');
      const valueEl = document.getElementById('health-score-value');
      const textEl = document.getElementById('health-score-text');

      // Animate Score
      const circumference = 2 * Math.PI * 56;
      const offset = circumference - (score / 100) * circumference;

      circle.style.strokeDashoffset = circumference; // Reset
      setTimeout(() => {
        circle.style.strokeDashoffset = offset;
      }, 100);

      // Color coding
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
        step: function() {
          valueEl.textContent = Math.floor(this.val);
        }
      });

      // Populate Issues
      const issuesList = $('#health-issues-list');
      issuesList.empty();

      const issues = report.quality?.issues || [];
      if (issues.length === 0) {
        issuesList.append(`
          <div
            class="flex items-center gap-3 rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-emerald-800 dark:border-emerald-800 dark:bg-emerald-900/30 dark:text-emerald-200">
            <svg class="h-5 w-5 flex-shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7" />
            </svg>
            <span class="font-medium">No major issues detected!</span>
          </div>
        `);
      } else {
        issues.forEach(issue => {
          issuesList.append(`
          <div
            class="flex items-start gap-3 rounded-lg border border-rose-200 bg-rose-50 p-3 text-rose-800 dark:border-rose-800 dark:bg-rose-900/30 dark:text-rose-200">
            <svg class="h-5 w-5 flex-shrink-0 mt-0.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
            </svg>
            <span>${issue}</span>
          </div>
          `);
        });
      }

      // Generate Missing Values Chart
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
            backgroundColor: 'rgba(244, 63, 94, 0.6)', // Rose-500
            borderColor: 'rgba(244, 63, 94, 1)',
            borderWidth: 1
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { display: false },
            tooltip: {
              callbacks: {
                label: (context) => `${context.raw}% Missing`
              }
            }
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
    
    # Find the last </script> before </body>
    body_pos = content.rfind('</body>')
    script_pos = content.rfind('</script>', 0, body_pos)
    
    if script_pos != -1:
        # Insert before </script>
        content = content[:script_pos] + health_js + '  ' + content[script_pos:]
        print("✅ Function added successfully!")
    else:
        print("❌ Could not find </script> tag")

# Write back
with open('templates/ingest/datastore_detail.html', 'w', encoding='utf-8') as f:
    f.write(content)

print("\n🎉 File updated!")
print("🔄 Refresh your browser (Ctrl+F5) and try clicking the Data Health button!")
