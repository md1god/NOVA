package com.nova.demo;

import android.os.Bundle;
import android.widget.TextView;
import androidx.appcompat.app.AppCompatActivity;

public class MainActivity extends AppCompatActivity {
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        TextView tv = new TextView(this);
        tv.setText("NOVA demo\\n\\nThis is a minimal Android shell for NOVA evidence.\\nSee docs/BLOCKED.md for full mobile runtime status.");
        tv.setTextSize(20);
        tv.setPadding(48, 96, 48, 48);
        setContentView(tv);
    }
}
