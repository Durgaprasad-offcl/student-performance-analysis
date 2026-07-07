import io
import base64
import matplotlib
matplotlib.use('Agg')  # Non-interactive backend for server environments
import matplotlib.pyplot as plt

def generate_explanation_chart(contributions, subject_name):
    """
    Generates a horizontal bar chart visualizing feature impacts (SHAP-like contributions)
    and returns a base64-encoded PNG image string.
    """
    features = [c["feature"] for c in contributions]
    impacts = [c["impact"] for c in contributions]
    
    # Sort by impact magnitude
    indices = sorted(range(len(impacts)), key=lambda i: abs(impacts[i]))
    features = [features[i] for i in indices]
    impacts = [impacts[i] for i in indices]
    
    # Style configuration
    plt.figure(figsize=(6.5, 3))
    colors = ['#f43f5e' if x < 0 else '#10b981' for x in impacts] # red for negative, green for positive
    
    bars = plt.barh(features, impacts, color=colors, height=0.55)
    
    # Draw reference line at 0
    plt.axvline(x=0, color='#64748b', linestyle='--', linewidth=0.8)
    
    # Title and Labels
    plt.title(f"Feature Impact on {subject_name} Prediction", fontsize=11, fontweight='bold', color='#1e293b')
    plt.xlabel("Impact on Predicted Final Score (%)", fontsize=9, color='#64748b')
    
    # Grid and borders styling
    plt.gca().spines['top'].set_visible(False)
    plt.gca().spines['right'].set_visible(False)
    plt.gca().spines['left'].set_color('#cbd5e1')
    plt.gca().spines['bottom'].set_color('#cbd5e1')
    plt.gca().tick_params(axis='both', which='major', labelsize=9, colors='#475569')
    plt.grid(axis='x', linestyle=':', alpha=0.6, color='#cbd5e1')
    
    # Value annotations on bars
    for bar in bars:
        width = bar.get_width()
        label_x = width + (2 if width >= 0 else -12)
        label_text = f"{width:+.1f}%"
        plt.text(label_x, bar.get_y() + bar.get_height()/2, label_text, 
                 va='center', ha='left' if width >= 0 else 'right', 
                 fontsize=8.5, fontweight='bold', color='#1e293b')
        
    plt.tight_layout()
    
    # Buffer save
    buf = io.BytesIO()
    plt.savefig(buf, format='png', dpi=150, bbox_inches='tight')
    plt.close()
    buf.seek(0)
    
    # Base64 string
    img_b64 = base64.b64encode(buf.read()).decode('utf-8')
    return f"data:image/png;base64,{img_b64}"
