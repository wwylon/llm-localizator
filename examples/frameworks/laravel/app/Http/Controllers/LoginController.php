<?php

namespace App\Http\Controllers;

class LoginController
{
    public function store()
    {
        return back()->with('status', __('auth.throttle', ['seconds' => 60]));
    }
}
