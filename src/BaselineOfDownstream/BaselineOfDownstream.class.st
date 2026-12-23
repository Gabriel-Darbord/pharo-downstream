"
I load the part of Downstream that runs in an image. The command line loads it by itself: load it by hand only to work on it.

- `Core`: what runs a project in an image.
- `Tests`: the tests of `Core`.

```smalltalk
Metacello new
	baseline: 'Downstream';
	repository: 'github://Gabriel-Darbord/pharo-downstream:main/src';
	load
```
"
Class {
	#name : 'BaselineOfDownstream',
	#superclass : 'BaselineOf',
	#category : 'BaselineOfDownstream',
	#package : 'BaselineOfDownstream'
}

{ #category : 'baselines' }
BaselineOfDownstream >> baseline: spec [

	<baseline>
	spec for: #common do: [
			spec
				package: 'Downstream-Runner';
				package: 'Downstream-Tests' with: [ spec requires: #( 'Downstream-Runner' ) ].
			spec
				group: 'default' with: #( 'Core' 'Tests' );
				group: 'Core' with: #( 'Downstream-Runner' );
				group: 'Tests' with: #( 'Downstream-Tests' ) ]
]
