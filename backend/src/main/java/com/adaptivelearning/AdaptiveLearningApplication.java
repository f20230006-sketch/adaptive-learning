package com.adaptivelearning;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.autoconfigure.security.servlet.UserDetailsServiceAutoConfiguration;

@SpringBootApplication(exclude = UserDetailsServiceAutoConfiguration.class)
public class AdaptiveLearningApplication {
    public static void main(String[] args) {
        SpringApplication.run(AdaptiveLearningApplication.class, args);
    }
}
